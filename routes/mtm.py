from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status, Query
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.crud.mtm import execute_payout, check_payout_status
from app.models.models import User, india_tz, WalletTransaction, PayoutBankAccount
from app.schemas.mtm import PayoutResponse, PayoutRequest, StatusCheckResponse
from app.schemas.payoutbanks import PayoutBankAccountOut, PayoutBankAccountUpdate, PayoutBankAccountCreate
from app.utils.authenticate import get_current_user
from app.utils.database import get_db

from decimal import Decimal, ROUND_HALF_UP
router = APIRouter()

@router.post("/initiate-payout", response_model=PayoutResponse)
async def initiate_payout(
    payload: PayoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await execute_payout(payload, current_user, db)


@router.post("/check-payout-status", response_model=StatusCheckResponse)
async def check_status(
    order_id: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return await check_payout_status(order_id, current_user, db)




def round2(val: float) -> float:
    return float(Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

MTMPAY_WEBHOOK_STATUS_MESSAGES = {
    101: "Success",
    102: "In Progress",
    103: "Failed",
    104: "Bank Server Down",
    105: "Pending",
    106: "OrderId does not exist",
    107: "Validation Error"
}
import logging

logger = logging.getLogger(__name__)

@router.post("/webhook-payout", response_model=PayoutResponse)
async def webhook_payout(
    request: Request,
    db: Session = Depends(get_db),
):
    payload = await request.json()
    logger.info(f"Received payload: {payload}")
    order_id = payload.get("OrderId")
    status_code = payload.get("status_code")
    #txn_id = payload.get("txn_id")
    #ref_id = payload.get("reference_id")

    if not order_id or status_code is None:
        raise HTTPException(status_code=400, detail="Missing OrderId or status_code")

    txn = db.query(WalletTransaction).filter_by(order_id=order_id).first()
    txn.description =payload
    db.commit()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction with given OrderId not found")

    payout_wallet = txn.payout_wallet
    if not payout_wallet:
        raise HTTPException(status_code=404, detail="Payout wallet not found")

    # ✅ Correct: Fetch the user using payout_wallet.user_id
    current_user = db.query(User).filter_by(id=payout_wallet.user_id).first()
    if not current_user:
        raise HTTPException(status_code=404, detail="User associated with payout wallet not found")

    if status_code == 101:  # ✅ Success
        payout_setup = current_user.api_merchant
        if not payout_setup:
            raise HTTPException(status_code=400, detail="API Merchant setup not found")

        # Calculate charge and GST
        amount = txn.amount
        if amount >= 1000:
            charge = round2((amount * payout_setup.payOut_neft_charges) / 100)
        else:
            charge = payout_setup.payOut_other_charges
        gst = round2((charge * 18.0) / 100)
        total_debit = round2(amount + charge + gst)

        if payout_wallet.balance < total_debit:
            raise HTTPException(status_code=400, detail="Insufficient balance for charges")

        payout_wallet.balance -= total_debit
        payout_wallet.last_updated = datetime.now(india_tz)

        # Update transaction
        txn.status = "success"
        txn.settle_amount = charge
        txn.gst = gst
        txn.balance_amount = total_debit
        #txn.reference_id = ref_id
        #txn.txn_id = txn_id

    elif status_code == 106:
        raise HTTPException(status_code=404, detail="OrderId does not exist")

    else:
        # Just update status
        txn.status = "pending" if status_code in [102, 105] else "failed"
        #txn.reference_id = ref_id
        #txn.txn_id = txn_id

    db.commit()

    return PayoutResponse(
        status_code=status_code,
        message=MTMPAY_WEBHOOK_STATUS_MESSAGES.get(status_code, "Unknown"),
        txn_id=txn.txn_id,
        reference_id=txn.reference_id,
        data=payload
    )


# Add record
@router.post("/createBankAc", response_model=PayoutBankAccountOut, status_code=status.HTTP_201_CREATED)
def create_bank_account(
        payload: PayoutBankAccountCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    exists = db.query(PayoutBankAccount).filter_by(
        user_id=current_user.id,
        account_number=payload.account_number
    ).first()
    if exists:
        raise HTTPException(status_code=400, detail="Bank account already exists.")

    account = PayoutBankAccount(user_id=current_user.id, **payload.dict())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.get("/getBanks")
def list_bank_accounts(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(PayoutBankAccount).filter(PayoutBankAccount.user_id == current_user.id)
    total = query.count()
    records = query.offset(skip).limit(limit).all()

    return JSONResponse(content={
        "data": [PayoutBankAccountOut.model_validate(b) for b in records],
        "total": total,
        "has_more": skip + limit < total
    })



# Update record
@router.put("/updateBanks/{id}", response_model=PayoutBankAccountOut)
def update_bank_account(
        id: int,
        payload: PayoutBankAccountUpdate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    account = db.query(PayoutBankAccount).filter_by(id=id, user_id=current_user.id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Bank account not found.")

    for field, value in payload.dict().items():
        setattr(account, field, value)

    db.commit()
    db.refresh(account)
    return account


# Delete record
@router.delete("/deleteBanks{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bank_account(
        id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    account = db.query(PayoutBankAccount).filter_by(id=id, user_id=current_user.id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Bank account not found.")

    db.delete(account)
    db.commit()
    return

