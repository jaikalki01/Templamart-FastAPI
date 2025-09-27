from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.models import *
from app.schemas.admin_schemas import *
from app.utils.hash_utils import hash_password


def add_settled_transaction(db: Session, user_id: int, settled_date:datetime, txn_id: str, amount: float, status: str = "success"):
    # Get Wallet
    wallet = db.query(Wallet).filter(Wallet.user_id == user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if wallet.balance < amount:
        raise HTTPException(status_code=400, detail="Insufficient wallet balance")

    # Create Transaction
    transaction = TransactionSettled(
        user_id=user_id,
        txn_id=txn_id,
        amount=amount,
        status=status,
        txn_type="debit",
        settled_date=settled_date,

    )
    db.add(transaction)
    wallet_transaction = WalletTransaction(
        wallet_id=wallet.id,
        transaction_type=TransactionTypeEnum.Settled,
        txn_id=txn_id,
        order_id=txn_id,
        amount=amount,
        settle_amount=amount,
        payIn_mode="Settled",
        status="success",
        credit_debit="debit",
        #created_at=settled_date
    )
    db.add(wallet_transaction)
    # Debit Wallet
    wallet.balance -= amount
    wallet.last_updated = datetime.now()

    db.commit()
    db.refresh(transaction)
    return transaction


def delete_settled_transaction(db: Session, txn_id: str):
    transaction = db.query(TransactionSettled).filter(TransactionSettled.txn_id == txn_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")
    transaction_wallet = db.query(WalletTransaction).filter(WalletTransaction.txn_id == txn_id).first()
    if not transaction_wallet:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.txn_type == "debit":
        # Revert wallet balance
        wallet = db.query(Wallet).filter(Wallet.user_id == transaction.user_id).first()
        if wallet:
            wallet.balance += transaction.amount
            wallet.last_updated = datetime.now()

    db.delete(transaction)
    db.delete(transaction_wallet)
    db.commit()
    return {"msg": "Transaction deleted and wallet updated"}


def update_settled_transaction(db: Session, txn_id: str, new_amount: float):
    transaction = db.query(TransactionSettled).filter(TransactionSettled.txn_id == txn_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.txn_type != "debit":
        raise HTTPException(status_code=400, detail="Only debit transactions can be updated")

    wallet = db.query(Wallet).filter(Wallet.user_id == transaction.user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    # Calculate adjustment
    diff = new_amount - transaction.amount

    if diff > 0:
        # Need to subtract more
        if wallet.balance < diff:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance for update")
        wallet.balance -= diff
    else:
        # Refund the difference
        wallet.balance += abs(diff)

    # Update transaction
    transaction.amount = new_amount
    #transaction.settled_date = datetime.now()
    wallet.last_updated = datetime.now()

    db.commit()
    db.refresh(transaction)
    return transaction


def add_payout_transaction(db: Session, user_id: int, settled_date:datetime, txn_id: str, amount: float, status: str = "success"):
    # Get Wallet
    wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")


    # Create Transaction
    transaction = TransactionSettled(
        user_id=user_id,
        txn_id=txn_id,
        amount=amount,
        status=status,
        txn_type="credit",
        settled_date=settled_date,

    )
    db.add(transaction)
    wallet_transaction = WalletTransaction(
        payout_wallet_id=wallet.id,
        transaction_type=TransactionTypeEnum.PayOut,
        txn_id=txn_id,
        order_id=txn_id,
        amount=amount,
        settle_amount=0,
        payIn_mode="Payout",
        status="success",
        credit_debit="credit",
        #created_at=settled_date
    )
    db.add(wallet_transaction)
    # Debit Wallet
    wallet.balance += amount
    wallet.last_updated = datetime.now()

    db.commit()
    db.refresh(transaction)
    return transaction


def delete_payout_transaction(db: Session, txn_id: str):
    transaction = db.query(TransactionSettled).filter(TransactionSettled.txn_id == txn_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")
    transaction_wallet = db.query(WalletTransaction).filter(WalletTransaction.txn_id == txn_id).first()
    if not transaction_wallet:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.txn_type == "credit":
        # Revert wallet balance
        wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == transaction.user_id).first()
        if wallet:
            wallet.balance -= transaction.amount
            wallet.last_updated = datetime.now()

    db.delete(transaction)
    db.delete(transaction_wallet)
    db.commit()
    return {"msg": "Transaction deleted and wallet updated"}


def update_payout_transaction(db: Session, txn_id: str, new_amount: float):
    transaction = db.query(TransactionSettled).filter(TransactionSettled.txn_id == txn_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.txn_type != "credit":
        raise HTTPException(status_code=400, detail="Only debit transactions can be updated")

    wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == transaction.user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    # Calculate adjustment
    diff = new_amount + transaction.amount

    if diff > 0:
        # Need to subtract more
        if wallet.balance < diff:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance for update")
        wallet.balance += diff
    else:
        # Refund the difference
        wallet.balance += abs(diff)

    # Update transaction
    transaction.amount = new_amount
    #transaction.settled_date = datetime.now()
    wallet.last_updated = datetime.now()

    db.commit()
    db.refresh(transaction)
    return transaction
