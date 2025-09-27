# mtmpay_service.py - Business Logic Layer (CRUD Functions)
import asyncio

import httpx
from datetime import datetime
from sqlalchemy.orm import Session

from fastapi import HTTPException
from decimal import Decimal, ROUND_HALF_UP
from app.models.models import User, WalletTransaction, TransactionTypeEnum, india_tz
from app.schemas.mtm import LoginRequest, LoginResponse, PayoutRequest, PayoutResponse, StatusCheckResponse
from app.utils.database import get_db
PAYOUT_URL = "https://api.mtmpay.in/partner/payout"
LOGIN_URL = "https://api.mtmpay.in/api-login-merchant"
STATUS_URL = "https://api.mtmpay.in/webhook/payout/checkstatus"
email="rohit@jaikalki.com"
password="Mtm@0369"
# -----------------
# Request Schemas
# -----------------



# -----------------
# CRUD Functions
# -----------------

async def login_to_mtmpay():
    async with httpx.AsyncClient() as client:
        response = await client.post(LOGIN_URL, json={
            "email": email,
            "password": password
        })

        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail="Invalid Login Credentials")

        data = response.json()
        token = data.get("access_token")
        if not token:
            raise HTTPException(status_code=500, detail="Token not found in response")

        return token

MTMPAY_STATUS_MESSAGES = {
    101: "Validation Error",
    102: "Authentication Failed",
    103: "Insufficient Balance",
    104: "Withdraw Limit Exceeded",
    105: "Service Inactive",
    106: "Success",
    107: "Transaction Initiated",
    108: "Transaction Pending",
    109: "Transaction In Progress",
    110: "Transaction Failed",
}


GST_PERCENTAGE = 18.0  # GST 18%

def round2(val: float) -> float:
    return float(Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

async def execute_payout(payload: PayoutRequest, user: User, db: Session) -> PayoutResponse:
    # ✅ Check for duplicate order_id
    existing_txn = db.query(WalletTransaction).filter_by(order_id=payload.order_id).first()
    if existing_txn:
        raise HTTPException(
            status_code=400,
            detail=f"Duplicate Order ID: Transaction with order_id '{payload.order_id}' already exists."
        )

    # ✅ Validate payout wallet and merchant setup
    payout_wallet = user.payout_wallet
    if not payout_wallet:
        raise HTTPException(status_code=400, detail="User payout wallet not found")

    payout_setup = user.api_merchant
    if not payout_setup:
        raise HTTPException(status_code=400, detail="API Merchant setup not found")

    # ✅ Calculate charges and GST
    if payload.amount >= 1000:
        charges = round2((payload.amount * payout_setup.payOut_neft_charges) / 100)
    else:
        charges = payout_setup.payOut_other_charges

    gst = round2((charges * GST_PERCENTAGE) / 100)
    total_debit_amount = round2(payload.amount + charges + gst)

    # ✅ Match-case based on balance check
    match True:
        case _ if payout_wallet.balance >= total_debit_amount:
            # ✅ Proceed with API call
            token = await login_to_mtmpay()
            if not token:
                raise HTTPException(status_code=403, detail="API token not configured")

            headers = {"Authorization": f"Bearer {token}"}

            async with httpx.AsyncClient() as client:
                response = await client.post(PAYOUT_URL, json={
                    "Amount": payload.amount,
                    "AccountNumber": payload.account_number,
                    "Bank": payload.bank,
                    "IFSC": payload.ifsc,
                    "Mode": payload.mode,
                    "OrderId": payload.order_id
                }, headers=headers)

            data = response.json()
            status_code = data.get("Status_code")
            msg_from_api = data.get("message")
            utr = data.get("data", {}).get("utr")

            # ✅ Deduct balance only if successful request
            if status_code in [106, 107, 108, 109]:
                payout_wallet.balance -= total_debit_amount
                payout_wallet.last_updated = datetime.now(india_tz)

            # ✅ Determine transaction status
            txn_status = (
                "success" if status_code == 106 else
                "pending" if status_code in [107, 108, 109] else
                "failed"
            )

            # ✅ Save transaction
            txn = WalletTransaction(
                payout_wallet_id=payout_wallet.id,
                transaction_type=TransactionTypeEnum.PayOut,
                credit_debit="debit",
                order_id=payload.order_id,
                reference_id=utr,
                txn_id=utr,
                amount=payload.amount,
                settle_amount=charges,
                gst=gst,
                balance_amount=total_debit_amount,
                status=txn_status,
                created_at=datetime.now(india_tz),
                description=f"ac:{payload.account_number}, amt:{payload.amount}, if:{payload.ifsc}, mo:{payload.mode}"
            )
            db.add(txn)
            db.commit()

            resolved_msg = MTMPAY_STATUS_MESSAGES.get(status_code, msg_from_api or "Unknown status")
            return PayoutResponse(
                status_code=status_code,
                message=resolved_msg,
                data={
                    "Amount": payload.amount,
                    "AccountNumber": payload.account_number,
                    "Bank": payload.bank,
                    "IFSC": payload.ifsc,
                    "Mode": payload.mode,
                    "OrderId": payload.order_id
                }
            )

        case _:
            # ❌ Insufficient balance case, log failure
            txn = WalletTransaction(
                payout_wallet_id=payout_wallet.id,
                transaction_type=TransactionTypeEnum.PayOut,
                credit_debit="debit",
                order_id=payload.order_id,
                reference_id="",
                txn_id="",
                amount=payload.amount,
                settle_amount=charges,
                gst=gst,
                balance_amount=total_debit_amount,
                status="failed",
                created_at=datetime.now(india_tz),
                description=f"ac:{payload.account_number}, amt:{payload.amount}, if:{payload.ifsc}, mo:{payload.mode} - Insufficient Balance"
            )
            db.add(txn)
            db.commit()
            return PayoutResponse(
                status_code=400,
                message="Insufficient balance after applying charges",
                data=payload.model_dump()
            )


MTMPAY_WEBHOOK_STATUS_MESSAGES = {
    101: "Success",
    102: "In Progress",
    103: "Failed",
    104: "Bank Server Down",
    105: "Pending",
    106: "OrderId does not exist",
    107: "Validation Error"
}

async def execute_payout_for_bulk(payload: PayoutRequest, user: User, db: Session) -> PayoutResponse:
    try:
        # Check for duplicate order_id
        if db.query(WalletTransaction).filter_by(order_id=payload.order_id).first():
            return PayoutResponse(
                status_code=400,
                message="Duplicate order_id",
                data=payload.model_dump()
            )

        # Get user wallet and merchant config
        payout_wallet = user.payout_wallet
        payout_setup = user.api_merchant

        if not payout_wallet:
            return PayoutResponse(status_code=400, message="Payout wallet not found", data=payload.model_dump())
        if not payout_setup:
            return PayoutResponse(status_code=400, message="API Merchant setup not found", data=payload.model_dump())

        # Calculate charges and GST
        match payload.amount:
            case amt if amt >= 1000:
                charges = round2((amt * payout_setup.payOut_neft_charges) / 100)
            case _:
                charges = payout_setup.payOut_other_charges

        gst = round2((charges * GST_PERCENTAGE) / 100)
        total_debit = round2(payload.amount + charges + gst)

        # ✅ Use match-case to handle balance sufficiency
        match True:
            case _ if payout_wallet.balance >= total_debit:

                # ✅ Sufficient balance — proceed with payout
                token = await login_to_mtmpay()
                if not token:
                    return PayoutResponse(status_code=403, message="API token not configured", data=payload.model_dump())

                # Deduct balance immediately
                payout_wallet.balance -= total_debit
                payout_wallet.last_updated = datetime.now(india_tz)

                # Add initial pending txn
                txn = WalletTransaction(
                    payout_wallet_id=payout_wallet.id,
                    transaction_type=TransactionTypeEnum.PayOut,
                    credit_debit="debit",
                    order_id=payload.order_id,
                    reference_id=None,
                    txn_id=None,
                    amount=payload.amount,
                    settle_amount=charges,
                    gst=gst,
                    balance_amount=total_debit,
                    status="pending",
                    created_at=datetime.now(india_tz),
                    description=f"ac:{payload.account_number}, amt:{payload.amount}, ifsc:{payload.ifsc}, mode:{payload.mode}"
                )
                db.add(txn)
                db.commit()

                # Call the payout API
                headers = {"Authorization": f"Bearer {token}"}
                async with httpx.AsyncClient() as client:
                    response = await client.post(PAYOUT_URL, json={
                        "Amount": payload.amount,
                        "AccountNumber": payload.account_number,
                        "Bank": payload.bank,
                        "IFSC": payload.ifsc,
                        "Mode": payload.mode,
                        "OrderId": payload.order_id
                    }, headers=headers)

                data = response.json()
                status_code = data.get("Status_code")
                msg_from_api = data.get("message", "")
                utr = data.get("data", {}).get("utr")

                # Update transaction based on response
                match status_code:
                    case 106:  # Success
                        txn.status = "success"
                        txn.txn_id = utr
                        txn.reference_id = utr
                    case 107 | 108 | 109:  # Pending
                        txn.status = "pending"
                        txn.txn_id = utr or txn.txn_id
                        txn.reference_id = utr or txn.reference_id
                    case _:  # Failed
                        txn.status = "failed"
                        txn.txn_id = "Reversed due to failure"
                        txn.reference_id = "Reversed due to failure"
                        payout_wallet.balance += total_debit  # refund
                        payout_wallet.last_updated = datetime.now(india_tz)

                db.commit()

                return PayoutResponse(
                    status_code=status_code,
                    message=MTMPAY_STATUS_MESSAGES.get(status_code, msg_from_api or "Unknown status"),
                    data={
                        "Amount": payload.amount,
                        "AccountNumber": payload.account_number,
                        "Bank": payload.bank,
                        "IFSC": payload.ifsc,
                        "Mode": payload.mode,
                        "OrderId": payload.order_id
                    }
                )

            case _:
                # ❌ Insufficient balance — skip API call
                return PayoutResponse(
                    status_code=400,
                    message="Insufficient balance after applying charges",
                    data=payload.model_dump()
                )

    except Exception as e:
        return PayoutResponse(
            status_code=500,
            message="Internal Error",
            data={**payload.model_dump(), "error": str(e)}
        )


"""async def execute_payout_for_bulk(payload: PayoutRequest, user: User, db: Session) -> PayoutResponse:
    try:
        # Check for duplicate order_id
        existing_txn = db.query(WalletTransaction).filter_by(order_id=payload.order_id).first()
        if existing_txn:
            return PayoutResponse(
                status_code=400,
                message="Duplicate order_id",
                data={
                    "Amount": payload.amount,
                    "AccountNumber": payload.account_number,
                    "Bank": payload.bank,
                    "IFSC": payload.ifsc,
                    "Mode": payload.mode,
                    "OrderId": payload.order_id
                }
            )

        token = await login_to_mtmpay()
        if not token:
            return PayoutResponse(
                status_code=403,
                message="API token not configured",
                data=payload.model_dump()
            )

        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient() as client:
            response = await client.post(PAYOUT_URL, json={
                "Amount": payload.amount,
                "AccountNumber": payload.account_number,
                "Bank": payload.bank,
                "IFSC": payload.ifsc,
                "Mode": payload.mode,
                "OrderId": payload.order_id
            }, headers=headers)

        data = response.json()
        status_code = data.get("Status_code")
        msg_from_api = data.get("message")
        utr = data.get("data", {}).get("utr")

        payout_wallet = user.payout_wallet
        if not payout_wallet:
            return PayoutResponse(
                status_code=400,
                message="User payout wallet not found",
                data=payload.model_dump()
            )

        total_debit_amount = payload.amount
        charges = 0.0
        gst = 0.0

        # Only apply charges if payout success or initiated
        if status_code in [106, 107, 108, 109]:
            payout_setup = user.api_merchant
            if not payout_setup:
                return PayoutResponse(
                    status_code=400,
                    message="API Merchant setup not found",
                    data=payload.model_dump()
                )

            if payload.amount >= 1000:
                charges = round2((payload.amount * payout_setup.payOut_neft_charges) / 100)
            else:
                charges = payout_setup.payOut_other_charges

            gst = round2((charges * GST_PERCENTAGE) / 100)
            total_debit_amount = round2(payload.amount + charges + gst)

            # Check for balance
            if payout_wallet.balance < total_debit_amount:
                return PayoutResponse(
                    status_code=400,
                    message="Insufficient balance after applying charges",
                    data=payload.model_dump()
                )

            # Deduct balance
            payout_wallet.balance -= total_debit_amount
            payout_wallet.last_updated = datetime.now(india_tz)

        txn_status = (
            "pending" if status_code in [107, 108, 109] else
            "success" if status_code == 106 else
            "failed"
        )

        txn = WalletTransaction(
            payout_wallet_id=payout_wallet.id,
            transaction_type=TransactionTypeEnum.PayOut,
            credit_debit="debit",
            order_id=payload.order_id,
            reference_id=utr,
            txn_id=utr,
            amount=payload.amount,
            settle_amount=charges,
            gst=gst,
            balance_amount=total_debit_amount,
            status=txn_status,
            created_at=datetime.now(india_tz),
            description=f"ac:{payload.account_number}, amt:{payload.amount}, if:{payload.ifsc}, mo:{payload.mode}"
        )

        db.add(txn)
        db.commit()

        resolved_msg = MTMPAY_STATUS_MESSAGES.get(status_code, msg_from_api or "Unknown status")

        return PayoutResponse(
            status_code=status_code,
            message=resolved_msg,
            data={
                "Amount": payload.amount,
                "AccountNumber": payload.account_number,
                "Bank": payload.bank,
                "IFSC": payload.ifsc,
                "Mode": payload.mode,
                "OrderId": payload.order_id
            }
        )

    except Exception as e:
        return PayoutResponse(
            status_code=500,
            message="Internal Error",
            data={**payload.model_dump(), "error": str(e)}
        )
"""
"""async def check_payout_status(order_id: str, current_user: User, db: Session) -> StatusCheckResponse:
    token = await login_to_mtmpay()
    if not token:
        raise HTTPException(status_code=403, detail="API token not configured")

    headers = {"Authorization": f"Bearer {token}"}
    data = {"orderid": order_id}



    async with httpx.AsyncClient() as client:
        response = await client.post(STATUS_URL, data=data, headers=headers)
    data = response.json()

    status_code = data.get("status_code")

    utr = data.get("data", {}).get("utr")

    if not order_id or status_code is None:
        raise HTTPException(status_code=400, detail="Missing OrderId or status_code")

    txn = db.query(WalletTransaction).filter_by(order_id=order_id).first()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction with given OrderId not found")

    payout_wallet = txn.payout_wallet
    if not payout_wallet:
        raise HTTPException(status_code=404, detail="Payout wallet not found")

    if status_code == 101 and txn.status != "success":  # ✅ Only process if not already success
        payout_setup = current_user.api_merchant
        if not payout_setup:
            raise HTTPException(status_code=400, detail="API Merchant setup not found")

        # Calculate charge and GST

        # Update transaction
        txn.status = "success"
        txn.reference_id = utr
        txn.txn_id = utr
        #db.commit()

    elif status_code == 106:
        raise HTTPException(status_code=404, detail="OrderId does not exist")

    else:
        # Just update status
        txn.status = "pending" if status_code in [102, 105] else "failed"


    db.commit()

    data = response.json()
    return StatusCheckResponse(
        status_code=data.get("status_code"),
        message=data.get("message", "Status retrieved successfully."),
        order_id=order_id,
        data=data
    )
"""

async def check_payout_status(order_id: str, current_user: User, db: Session) -> StatusCheckResponse:
    token = await login_to_mtmpay()
    if not token:
        raise HTTPException(status_code=403, detail="API token not configured")

    headers = {"Authorization": f"Bearer {token}"}
    payload = {"orderid": order_id}

    async with httpx.AsyncClient() as client:
        response = await client.post(STATUS_URL, data=payload, headers=headers)

    data = response.json()
    status_code = data.get("status_code") or data.get("Status_code")
    message = data.get("message", "No message")
    utr = data.get("data", {}).get("utr") or data.get("data", {}).get("txnId")

    if not order_id or status_code is None:
        raise HTTPException(status_code=400, detail="Missing OrderId or status_code")

    txn = db.query(WalletTransaction).filter_by(order_id=order_id).first()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    payout_wallet = txn.payout_wallet
    if not payout_wallet:
        raise HTTPException(status_code=404, detail="Payout wallet not found")

    # If already successful, return early
    if txn.status == "success":
        return StatusCheckResponse(
            status_code=status_code,
            message="Already marked as success.",
            order_id=order_id,
            data=data,
        )

    # If success
    if txn.status == "success":
        return StatusCheckResponse(
            status_code=status_code,
            message="Already marked as success.",
            order_id=order_id,
            data=data,
        )

    if status_code == 101:
        txn.status = "success"
        txn.reference_id = utr
        txn.txn_id = utr
        db.commit()
        return StatusCheckResponse(
            status_code=status_code,
            message="Transaction marked as success.",
            order_id=order_id,
            data=data,
        )

    elif status_code in [103, 106, 107]:
        # Mark as failed and reverse debit if previously debited
        if txn.status in ["pending", "in_progress"]:
            amount = txn.amount or 0
            gst = txn.gst or 0
            charges = txn.settle_amount or 0
            refund_total = round2(amount + charges + gst)

            payout_wallet.balance += refund_total
            payout_wallet.last_updated = datetime.now(india_tz)

            txn.status = "failed"
            txn.reference_id ="Reversed due to failed status"
            txn.txn_id = "Reversed due to failed status"

            db.commit()

        return StatusCheckResponse(
            status_code=status_code,
            message="Transaction failed — debited amount reversed.",
            order_id=order_id,
            data=data,
        )

    elif status_code in [102, 104, 105]:
        txn.status = "pending"
        txn.reference_id = utr or "pending"
        txn.txn_id = utr or "pending"
        db.commit()
        return StatusCheckResponse(
            status_code=status_code,
            message="Transaction still pending or in progress.",
            order_id=order_id,
            data=data,
        )

def get_user_by_id(user_id: int, db: Session):
    return db.query(User).filter(User.id == user_id).first()

import logging

logger = logging.getLogger(__name__)
async def background_status_checker():
    logger.info("✅ Background status checker started.")
    while True:
        await asyncio.sleep(300)  # Every 5 minutes
        with get_db() as db:
            # Filter: only pending debit payout transactions
            pending_txns = db.query(WalletTransaction).filter(
                WalletTransaction.status == "pending",
                WalletTransaction.transaction_type == TransactionTypeEnum.PayOut,
                WalletTransaction.credit_debit == "debit"
            ).all()

            for txn in pending_txns:
                try:
                    logger.info("🔄 Running auto status check...")
                    user = get_user_by_id(txn.payout_wallet.user_id, db)
                    await check_payout_status(txn.order_id, user, db)
                except Exception as e:
                    #print(f"[AUTO CHECK] Failed to process txn {txn.order_id}: {e}")
                    logger.error(f"❌ Error in background task: {str(e)}")