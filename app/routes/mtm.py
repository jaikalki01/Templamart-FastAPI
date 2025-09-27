import uuid
from datetime import datetime
from typing import List, Dict

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.crud.mtm import execute_payout, check_payout_status, execute_payout_for_bulk
from app.models.models import User, india_tz, WalletTransaction, PayoutBankAccount
from app.schemas.mtm import PayoutResponse, PayoutRequest, StatusCheckResponse, TransactionResponseList, TransactionItem
from app.schemas.payoutbanks import PayoutBankAccountOut, PayoutBankAccountUpdate, PayoutBankAccountCreate
from app.utils.authenticate import get_current_user
from app.utils.database import get_db

from fastapi.responses import StreamingResponse
import csv, io
from io import StringIO
from decimal import Decimal, ROUND_HALF_UP
router = APIRouter()

@router.post("/initiate-payout", response_model=PayoutResponse)
async def initiate_payout(
    payload: PayoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await execute_payout(payload, current_user, db)







@router.post("/bulk-payout")
async def bulk_payout_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not file.filename.endswith(".csv"):
        return {"detail": "Only CSV files are supported."}

    contents = await file.read()
    decoded = contents.decode("utf-8")
    reader = csv.DictReader(io.StringIO(decoded))

    output = StringIO()
    fieldnames = [
        "account_number", "ifsc", "bank_name", "amount", "mode",
        "order_id", "status", "message", "error"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for row in reader:
        # Skip empty or invalid rows
        if not row.get("account_number") or not row.get("amount"):
            continue

        try:
            # Validate required fields

            if not row.get("ifsc"):
                raise ValueError("Missing 'ifsc'")
            if not row.get("account_number"):
                raise ValueError("Missing 'account_number'")
            if not row.get("amount"):
                raise ValueError("Missing 'amount'")
            if not row.get("mode"):
                raise ValueError("Missing 'mode'")

            payload = PayoutRequest(
                amount=int(row["amount"]),
                account_number=row["account_number"],
                bank=row.get("bank_name", "NA"),
                ifsc=row["ifsc"],
                mode=row["mode"],
                order_id=f"GRU{int(datetime.now().timestamp() * 1000)}"
            )

            result = await execute_payout_for_bulk(payload, current_user, db)

            writer.writerow({
                "account_number": payload.account_number,
                "ifsc": payload.ifsc,
                "bank_name": payload.bank,
                "amount": payload.amount,
                "mode": payload.mode,
                "order_id": payload.order_id,
                "status": "success" if result.status_code in [106] else
                "pending" if result.status_code in [107, 108, 109] else
                "failed",
                "message": result.message,
                "error": ""
            })

        except Exception as e:
            writer.writerow({
                "account_number": row.get("account_number"),
                "ifsc": row.get("ifsc", ""),
                "bank_name": row.get("bank_name", ""),
                "amount": row.get("amount", ""),
                "mode": row.get("mode", ""),
                "order_id": "",
                "status": "error",
                "message": "Exception occurred",
                "error": str(e)
            })

    output.seek(0)
    filename = f"bulk_payout_result_{datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})



@router.post("/check-payout-status", response_model=StatusCheckResponse)
async def check_status(
    order_id: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return await check_payout_status(order_id, current_user, db)

@router.post("/check-all-pending-status", response_model=List[StatusCheckResponse])
async def check_all_pending_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    txns = db.query(WalletTransaction)\
        .filter(WalletTransaction.payout_wallet.has(user_id=current_user.id))\
        .filter(WalletTransaction.status == "pending")\
        .filter(WalletTransaction.credit_debit == "debit")\
        .all()

    if not txns:
        raise HTTPException(status_code=404, detail="No pending transactions found")

    results = []
    for txn in txns:
        try:
            result = await check_payout_status(txn.order_id, current_user, db)
            results.append(result)
        except Exception as e:
            results.append(StatusCheckResponse(
                order_id=txn.order_id,
                status_code=500,
                message=str(e),
                data={}
            ))

    return results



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
        "data": [PayoutBankAccountOut.model_validate(b).model_dump() for b in records],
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
@router.delete("/deleteBanks/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bank_account(
        account_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    account = db.query(PayoutBankAccount).filter_by(id=account_id, user_id=current_user.id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Bank account not found.")

    db.delete(account)
    db.commit()
    return

@router.get("/transactions", response_model=TransactionResponseList)
async def list_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    total = db.query(WalletTransaction).filter(WalletTransaction.payout_wallet.has(user_id=current_user.id)).count()

    txns = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.payout_wallet.has(user_id=current_user.id), WalletTransaction.credit_debit=="debit")
        .order_by(WalletTransaction.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    # Manually convert transactions to dict with proper formatting
    serialized = [
        TransactionItem(
            order_id=txn.order_id,
            amount=txn.amount,
            status=txn.status,
            created_at=txn.created_at.isoformat(),  # 👈 Convert datetime to string
            description=txn.description,
            settle_amount=float(txn.settle_amount or 0),
            gst=float(txn.gst or 0),
            txn_id=txn.txn_id or "",  # 👈 Optional fallback
        )
        for txn in txns
    ]

    return {
        "total": total,
        "transactions": serialized,
    }

@router.get("/charges", response_model=dict)
async def get_static_payout_charges(
    current_user: User = Depends(get_current_user)
):
    merchant = current_user.api_merchant
    if not merchant:
        raise HTTPException(status_code=404, detail="API merchant config not found")

    return {
        "below_or_equal_1000": merchant.payOut_other_charges,
        "above_1000": f"{merchant.payOut_neft_charges}%"  # format as percent string
    }


@router.get("/wallet/balance")
async def get_wallet_balance(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    payout_wallet = current_user.payout_wallet
    if not payout_wallet:
        return {"balance": 0.0}

    return {
        "balance": float(payout_wallet.balance)
    }