import json
import logging
import os
import shutil
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File, Query

from fastapi.templating import Jinja2Templates
from sqlalchemy import and_, func, cast, Date, or_, desc
from starlette import status
from starlette.requests import Request
from starlette.responses import JSONResponse, FileResponse, StreamingResponse
from starlette.status import HTTP_303_SEE_OTHER
#from dateutil.relativedelta import relativedelta
from dateutil.relativedelta import relativedelta
import pandas as pd
from io import BytesIO
from app.models.models import *
from app.schemas.merchant_schemas import *
#from app.crud.seller_crud import *
from app.utils.authenticate import seller_required, get_current_user, login_required, api_seller_required
from app.utils.database import get_db
from app.utils.hash_utils import  verify_password, hash_password

router = APIRouter()
templates = Jinja2Templates(directory="templates")
domain = "https://templamart.com"
from pathlib import Path
from fastapi import HTTPException, Depends
from sqlalchemy.orm import Session
from typing import Dict, Any  # More precise than just Dict
UPLOAD_DIR = "static/kyc"
Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

"""def save_file(file: Optional[UploadFile]) -> Optional[str]:
    if file is None:
        return None
    filename = f"{uuid4().hex}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    with open(file_path, "wb") as f:
        f.write(file.file.read())
    return file_path
"""
def save_file(file: Optional[UploadFile], old_file_path: Optional[str] = None) -> Optional[str]:
    if file is None:
        return old_file_path  # Keep existing file if no new one uploaded

    # Remove old file if it exists
    if old_file_path and os.path.exists(old_file_path):
        os.remove(old_file_path)

    filename = f"{uuid4().hex}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as f:
        f.write(file.file.read())

    return file_path

@router.get("/profile", response_model=MerchantProfileResponse)
async def get_merchant_profile(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Get merchant profile information.

    Returns:
        Dict with merchant profile details (name, email, phone)

    Raises:
        HTTPException: 403 if user is not a merchant
    """
    # Ensure user is a merchant (role 2)
    if current_user.role != 2:  # Assuming 2 is merchant role
        raise HTTPException(
            status_code=403,
            detail="Only merchant accounts can access this endpoint"
        )

    # Return profile data
    return {
        "name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone_number
    }



@router.post("/change-password")
def change_password(
    data: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not verify_password(data.currentPassword, current_user.password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    current_user.password = hash_password(data.newPassword)
    db.commit()

    return {"message": "Password updated successfully"}

@router.post("/company-documents")
async def create_or_update_company_documents(
    business_type: Optional[str] = Form(None),
    gst_no: Optional[str] = Form(None),
    #coi_number: Optional[str] = Form(None),
    company_pan: Optional[str] = Form(None),
    company_name: Optional[str] = Form(None),
    website_url: Optional[str] = Form(None),
    company_email: Optional[str] = Form(None),
    company_contact_number: Optional[str] = Form(None),
    cin_no: Optional[str] = Form(None),
    ip_address: Optional[str] = Form(None),
    company_policy_url: Optional[str] = Form(None),
    terms_policy_url: Optional[str] = Form(None),
    refund_policy_url: Optional[str] = Form(None),
    privacy_policy_url: Optional[str] = Form(None),
    shipping_policy_url: Optional[str] = Form(None),

    gst_certificate: Optional[UploadFile] = File(None),
    coi_certificate: Optional[UploadFile] = File(None),
    moa: Optional[UploadFile] = File(None),
    aoa: Optional[UploadFile] = File(None),
    company_pan_img: Optional[UploadFile] = File(None),
    rent_agreement_or_electricity: Optional[UploadFile] = File(None),
    board_resolution: Optional[UploadFile] = File(None),
    criminal_undertaking: Optional[UploadFile] = File(None),
    cancel_cheque: Optional[UploadFile] = File(None),
    bank_statement: Optional[UploadFile] = File(None),
    bou_doc: Optional[UploadFile] = File(None),

    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        existing_doc = db.query(CompanyDocument).filter_by(user_id=current_user.id).first()

        base_data = {
            "user_id": current_user.id,
            "business_type": business_type,
            "gst_no": gst_no,
            "coi_number": cin_no,
            "company_pan": company_pan,
            "company_name": company_name,
            "website_url": website_url,
            "company_email": company_email,
            "company_contact_number": company_contact_number,
            "cin_no": cin_no,
            "ip_address": ip_address,
            "company_policy_url": company_policy_url,
            "terms_policy_url": terms_policy_url,
            "refund_policy_url": refund_policy_url,
            "privacy_policy_url": privacy_policy_url,
            "shipping_policy_url": shipping_policy_url,
        }

        base_data = {k: v for k, v in base_data.items() if v is not None}

        if existing_doc:
            # Handle file updates
            base_data.update({
                "gst_certificate": save_file(gst_certificate, existing_doc.gst_certificate),
                "coi_certificate": save_file(coi_certificate, existing_doc.coi_certificate),
                "moa": save_file(moa, existing_doc.moa),
                "aoa": save_file(aoa, existing_doc.aoa),
                "company_pan_img": save_file(company_pan_img, existing_doc.company_pan_img),
                "rent_agreement_or_electricity": save_file(rent_agreement_or_electricity, existing_doc.rent_agreement_or_electricity),
                "board_resolution": save_file(board_resolution, existing_doc.board_resolution),
                "criminal_undertaking": save_file(criminal_undertaking, existing_doc.criminal_undertaking),
                "cancel_cheque": save_file(cancel_cheque, existing_doc.cancel_cheque),
                "bank_statement": save_file(bank_statement, existing_doc.bank_statement),
                "bou_doc": save_file(bou_doc, existing_doc.bou_doc),
            })

            # Update existing record
            for key, value in base_data.items():
                setattr(existing_doc, key, value)

            db.commit()
            db.refresh(existing_doc)
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Company documents updated successfully", "document_id": existing_doc.id}
            )

        else:
            # First time upload
            base_data.update({
                "gst_certificate": save_file(gst_certificate),
                "coi_certificate": save_file(coi_certificate),
                "moa": save_file(moa),
                "aoa": save_file(aoa),
                "company_pan_img": save_file(company_pan_img),
                "rent_agreement_or_electricity": save_file(rent_agreement_or_electricity),
                "board_resolution": save_file(board_resolution),
                "criminal_undertaking": save_file(criminal_undertaking),
                "cancel_cheque": save_file(cancel_cheque),
                "bank_statement": save_file(bank_statement),
                "bou_doc": save_file(bou_doc),
            })

            new_doc = CompanyDocument(**base_data)
            db.add(new_doc)
            db.commit()
            db.refresh(new_doc)

            return JSONResponse(
                status_code=status.HTTP_201_CREATED,
                content={"message": "Company documents uploaded successfully", "document_id": new_doc.id}
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")

@router.get("/kyc/status")
def get_kyc_status(current_user: int = Depends(get_current_user), db: Session = Depends(get_db)):
    kyc = db.query(CompanyDocument).filter(CompanyDocument.user_id == current_user.id).first()
    if not kyc:
        return {"approved": False}
    return {"approved": kyc.approval}

@router.get("/kyc/file")
def get_kyc_file(
    field_name: str = Query(...),
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    kyc = db.query(CompanyDocument).filter(CompanyDocument.user_id == current_user.id).first()
    if not kyc:
        raise HTTPException(status_code=404, detail="KYC not found")

    file_path = getattr(kyc, field_name, None)
    if not file_path:
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(file_path, media_type="application/pdf")

@router.get("/kyc/preview", response_model=KYCResponse)
def get_kyc_preview(current_user: int = Depends(get_current_user), db: Session = Depends(get_db)):
    kyc = db.query(CompanyDocument).filter(CompanyDocument.user_id == current_user.id).first()
    if not kyc:
        raise HTTPException(status_code=404, detail="KYC not found")
    return kyc







def save_file_dir(file: UploadFile) -> str:
    if not os.path.exists(UPLOAD_DIR):
        os.makedirs(UPLOAD_DIR)
    ext = file.filename.split(".")[-1]
    filename = f"{uuid4()}.{ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return file_path

def delete_file(path: str):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass

@router.post("/company-directors")
async def create_or_update_directors(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        form_data = await request.form()

        # Parse fields as lists
        names: List[str] = form_data.getlist("names")
        aadhaars: List[str] = form_data.getlist("aadhaars")
        pans: List[str] = form_data.getlist("pans")
        shares: List[str] = form_data.getlist("shares")
        types: List[str] = form_data.getlist("types")

        aadhaar_imgs = request._form.getlist("aadhaar_imgs")
        pan_imgs = request._form.getlist("pan_imgs")

        if not all([names, aadhaars, pans, shares, types, aadhaar_imgs, pan_imgs]):
            raise HTTPException(status_code=400, detail="Missing director information or files")

        director_data = []
        for i in range(len(names)):
            try:
                aadhaar_file: UploadFile = aadhaar_imgs[i]
                pan_file: UploadFile = pan_imgs[i]

                if not aadhaar_file or not pan_file:
                    raise HTTPException(status_code=400, detail=f"Aadhaar or PAN file missing for director {i + 1}")

                aadhaar_path = save_file(aadhaar_file)
                pan_path = save_file(pan_file)

                share_value = float(shares[i])
                director_data.append({
                    "member_type": types[i],
                    "name": names[i],
                    "aadhaar": aadhaars[i],
                    "pan": pans[i],
                    "share": share_value,
                    "aadhaar_img": aadhaar_path,
                    "pan_img": pan_path,
                    "user_id": current_user.id
                })
            except Exception as file_err:
                raise HTTPException(status_code=400, detail=f"Error processing director {i + 1}: {str(file_err)}")

        total_share = sum(d['share'] for d in director_data)
        if total_share != 100:
            raise HTTPException(status_code=400, detail="Total share percentage must equal 100%")

        # Clear existing directors for user
        db.query(CompanyDirector).filter_by(user_id=current_user.id).delete()

        # Add new entries
        for director in director_data:
            db_director = CompanyDirector(
                user_id=director["user_id"],
                member_type=director["member_type"],
                director_name=director["name"],
                director_aadhaar=director["aadhaar"],
                director_pan=director["pan"],
                director_aadhaar_img=director["aadhaar_img"],
                director_pan_img=director["pan_img"],
                director_share=director["share"]
            )
            db.add(db_director)

        db.commit()
        return {"message": "Directors updated successfully"}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error saving directors: {str(e)}")

@router.get("/company-directors", response_model=List[CompanyDirectorResponse])
def get_directors_for_current_user(
    db: Session = Depends(get_db),
    current_user: int = Depends(get_current_user)
):
    directors = db.query(CompanyDirector).filter(CompanyDirector.user_id == current_user.id).all()
    return directors










# API Endpoints
@router.post("/bank_accounts", response_model=BankAccount)
def create_bank_account(account: BankAccountCreate, db: Session = Depends(get_db), current_user: int = Depends(get_current_user)):
    # Check if user exists
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check max 4 accounts per user
    existing_accounts = db.query(UserBankAccount).filter(UserBankAccount.user_id == current_user.id).count()
    if existing_accounts >= 4:
        raise HTTPException(status_code=400, detail="Maximum 4 bank accounts allowed per user")

    # If setting as primary, unset any existing primary
    if account.is_primary:
        db.query(UserBankAccount).filter(
            UserBankAccount.user_id == current_user.id,
            UserBankAccount.is_primary == True
        ).update({"is_primary": False})

    db_account = UserBankAccount(**account.dict(), user_id=current_user.id)
    db.add(db_account)
    db.commit()
    db.refresh(db_account)
    return db_account

@router.put("/bank_accounts/set_primary", response_model=BankAccount)
def set_primary_account(account_id: int, db: Session = Depends(get_db), current_user: int = Depends(get_current_user)):


    account = db.query(UserBankAccount).filter(
        and_(
            UserBankAccount.id == account_id,
            UserBankAccount.user_id == current_user.id
        )
    ).first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Unset primary for all other accounts of the same user
    db.query(UserBankAccount).filter(
        and_(
            UserBankAccount.user_id == current_user.id,
            UserBankAccount.id != account_id
        )
    ).update({"is_primary": False})

    # Set this account as primary
    account.is_primary = True

    db.commit()
    db.refresh(account)
    return account



@router.get("/bank_accounts", response_model=List[BankAccount])
def get_user_bank_accounts( db: Session = Depends(get_db), current_user: int = Depends(get_current_user)):
    accounts = db.query(UserBankAccount).filter(UserBankAccount.user_id == current_user.id).all()
    return accounts

@router.put("/bank_accounts/{account_id}", response_model=BankAccount)
def update_bank_account(
    account_id: int,
    account_data: BankAccountCreate,
    db: Session = Depends(get_db),
    current_user: int = Depends(get_current_user)
):



    account = db.query(UserBankAccount).filter(and_(UserBankAccount.id == account_id,UserBankAccount.user_id == current_user.id)).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.approval:
        raise HTTPException(
            status_code=403,
            detail="Cannot delete an approved account"
        )
    # If setting as primary, unset any existing primary
    if account_data.is_primary and not account.is_primary:
        db.query(UserBankAccount).filter(
            UserBankAccount.user_id == account.user_id,
            UserBankAccount.is_primary == True
        ).update({"is_primary": False})

    for key, value in account_data.dict().items():
        setattr(account, key, value)

    db.commit()
    db.refresh(account)
    return account


@router.delete("/bank_accounts")
def delete_bank_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: int = Depends(get_current_user)
):
    account = db.query(UserBankAccount).filter(
        and_(
            UserBankAccount.id == account_id,
            UserBankAccount.user_id == current_user.id
        )
    ).first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.approval:
        raise HTTPException(
            status_code=403,
            detail="Cannot delete an approved account"
        )

    db.delete(account)
    db.commit()
    return {"message": "Account deleted successfully"}


@router.get("/bank-accounts/status")
def list_bank_accounts(current_user: int = Depends(get_current_user), db: Session = Depends(get_db)):
    accounts = (
        db.query(UserBankAccount)
        .filter(UserBankAccount.user_id == current_user.id)
        .all()
    )

    return [
        {

            "account_holder_name": account.account_holder_name if account.account_holder_name else "xyz",
            "bank_name": account.bank_name if account.bank_name else "xyz",
            "approval": account.approval if account.approval else False
        }
        for account in accounts
    ]


@router.post("/ticket_sizes", response_model=TicketSizeCreate)
def create_ticket_size(
        ticket_size: TicketSizeCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Create a new ticket size for the current user
    """
    # Validate ticket size range
    if ticket_size.size < 100 or ticket_size.size > 49000:
        raise HTTPException(
            status_code=400,
            detail="Ticket size must be between 100 and 49,000"
        )

    # Check if the user already has this ticket size
    existing_size = db.query(TicketSize).filter(
        TicketSize.user_id == current_user.id,
        TicketSize.size == ticket_size.size
    ).first()

    if existing_size:
        raise HTTPException(
            status_code=400,
            detail="This ticket size already exists for your account"
        )

    db_ticket_size = TicketSize(
        size=ticket_size.size,
        user_id=current_user.id,
        created_at=datetime.now()
    )
    db.add(db_ticket_size)
    db.commit()
    db.refresh(db_ticket_size)
    return db_ticket_size




@router.post("/ticket_sizes/batch")
def batch_create_ticket_sizes(
    request: TicketSizesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    sizes = request.sizes
    logging.info(f"Incoming sizes: {sizes}")

    if not sizes:
        raise HTTPException(status_code=400, detail="No sizes provided")

    ticket_size_objs = [TicketSize(user_id=current_user.id, size=s) for s in sizes]
    db.bulk_save_objects(ticket_size_objs)
    db.commit()

    return {"success": True, "message": "Ticket sizes added"}



@router.get("/ticket_sizes", response_model=PaginatedTicketSizeResponse)
def read_ticket_sizes(
    page: int = Query(1, ge=1),
    limit: int = Query(10, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get ticket sizes with pagination
    """
    query = db.query(TicketSize).filter(TicketSize.user_id == current_user.id)

    total = query.count()
    offset = (page - 1) * limit
    ticket_sizes = query.offset(offset).limit(limit).all()

    return {
        "success": True,
        "data": ticket_sizes,  # Always a list (even if empty)
        "count": len(ticket_sizes),
        "total": total,
        "page": page,
        "limit": limit
    }



@router.delete("/ticket_sizes")
def delete_all_ticket_sizes(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Delete all ticket sizes for the current user
    """
    result = db.query(TicketSize).filter(TicketSize.user_id == current_user.id).delete()
    db.commit()
    return {"message": f"Deleted {result} ticket sizes"}


@router.delete("/ticket_sizes/{size_id}")
def delete_ticket_size(
        size_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Delete a specific ticket size
    """
    ticket_size = db.query(TicketSize).filter(
        TicketSize.id == size_id,
        TicketSize.user_id == current_user.id
    ).first()

    if not ticket_size:
        raise HTTPException(status_code=404, detail="Ticket size not found")

    db.delete(ticket_size)
    db.commit()
    return {"message": "Ticket size deleted successfully"}





@router.get("/transactions", response_model=PaginatedTransactions)
def get_transactions(
        page: int = Query(1, ge=1),
        limit: int = Query(10, le=1000),
        transaction_type: Optional[TransactionTypeEnum] = None,
        status: Optional[TransactionStatus] = None,
        #customer_id: Optional[int] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        search: Optional[str] = None,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Get paginated transactions with filters
    """
    query = db.query(WalletTransaction).filter(
        WalletTransaction.wallet.has(user_id=current_user.id)
    )

    # Apply filters
    if transaction_type:
        query = query.filter(WalletTransaction.transaction_type == transaction_type)
    if status:
        query = query.filter(WalletTransaction.status == status)

    if start_date:
        query = query.filter(WalletTransaction.created_at >= start_date)
    if end_date:
        query = query.filter(WalletTransaction.created_at <= end_date)
    if search:
        query = query.filter(
            (WalletTransaction.reference_id.ilike(f"%{search}%")) |
            (WalletTransaction.txn_id.ilike(f"%{search}%")) |
            (WalletTransaction.order_id.ilike(f"%{search}%"))
        )

    total = query.count()
    offset = (page - 1) * limit
    transactions = query.order_by(desc(WalletTransaction.id)).offset(offset).limit(limit).all()

    # Join with customer data
    transaction_data = []
    for tx in transactions:
        tx_data = tx.__dict__
        if tx.customer:
            tx_data["customer_name"] = tx.customer.name
            tx_data["customer_email"] = tx.customer.email
            tx_data["customer_phone"] = tx.customer.phone
        transaction_data.append(tx_data)

    return {
        "success": True,
        "data": transaction_data,
        "count": len(transactions),
        "total": total,
        "page": page,
        "limit": limit
    }

@router.get("/transactions/chart")
def get_transaction_chart(
    transaction_type: TransactionTypeEnum = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    group_by: str = Query("day"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if group_by != "day":
            return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported group_by value"})

        if transaction_type == TransactionTypeEnum.PayIn:
            result_collection = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.amount).label("total_amount")
            ).filter(
                WalletTransaction.wallet.has(user_id=current_user.id),
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayIn',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            result_settle = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.settle_amount).label("total_amount")
            ).filter(
                WalletTransaction.wallet.has(user_id=current_user.id),
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayIn',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            return {
                "success": True,
                "data": {
                    "PayIn": [
                        {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                        for row in result_collection
                    ],
                    "payin_settled": [
                        {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                        for row in result_settle
                    ]
                }
            }

        elif transaction_type == TransactionTypeEnum.Settled:
            results_settled = db.query(
                func.date(TransactionSettled.settled_date).label("date"),
                func.sum(TransactionSettled.amount).label("total_amount")
            ).filter(
                TransactionSettled.user_id == current_user.id,
                TransactionSettled.status == "success",
                TransactionSettled.settled_date >= start_dt,
                TransactionSettled.settled_date <= end_dt
            ).group_by(func.date(TransactionSettled.settled_date)).order_by(func.date(TransactionSettled.settled_date)).all()

            return {
                "success": True,
                "data": {
                    "Settled": [
                        {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                        for row in results_settled
                    ]
                }
            }

        elif transaction_type == TransactionTypeEnum.PayOut:
            results = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.amount).label("total_amount")
            ).filter(
                WalletTransaction.payout_wallet.has(user_id=current_user.id),
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayOut',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            return {
                "success": True,
                "data": {
                    "PayOut": [
                        {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                        for row in results
                    ]
                }
            }

        else:
            return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported transaction_type"})

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})




@router.get("/dashboard/wallet-stats")
def get_wallet_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    date: Optional[str] = Query(None, description="Filter data by date (YYYY-MM-DD)")
):
    now = datetime.now()

    if date:
        try:
            selected_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    else:
        selected_date = None

    if selected_date:
        today_start = datetime(selected_date.year, selected_date.month, selected_date.day)
        yesterday_start = today_start - timedelta(days=1)
    else:
        today_start = None
        yesterday_start = None

    def calculate_trend(current: float, previous: float):
        if previous == 0 or previous is None:
            return {"value": None, "isPositive": None}
        change = ((current - previous) / previous) * 100
        return {"value": round(abs(change), 2), "isPositive": change >= 0}

    # Get current_user wallet IDs
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None

    # Wallet balances
    wallet_balance = wallet.balance if wallet else 0.0
    payout_balance = payout_wallet.balance if payout_wallet else 0.0

    # Date-filtered PayIn and PayOut Volume
    def get_sum_amount(query_filter):
        return db.query(func.sum(WalletTransaction.amount)).filter(*query_filter).scalar() or 0.0
    def get_sum_charges(query_filter):
        return db.query(func.sum(WalletTransaction.balance_amount)).filter(*query_filter).scalar() or 0.0
    def get_sum_gst(query_filter):
        return db.query(func.sum(WalletTransaction.gst)).filter(*query_filter).scalar() or 0.0
    def get_sum_settled(query_filter):
        return db.query(func.sum(WalletTransaction.settle_amount)).filter(*query_filter).scalar() or 0.0

    def get_transaction_count(query_filter):
        return db.query(func.count(WalletTransaction.id)).filter(*query_filter).scalar() or 0

    # Filter conditions
    payin_filter_today = [
        WalletTransaction.wallet_id == wallet_id,
        WalletTransaction.transaction_type == 'payin',
        WalletTransaction.status == 'success'
    ]

    payout_filter_today = [
        WalletTransaction.payout_wallet_id == payout_wallet_id,
        WalletTransaction.transaction_type == 'payout',
        WalletTransaction.status == 'success'
    ]
    if today_start:
        payin_filter_today += [WalletTransaction.created_at >= today_start]

        payout_filter_today += [WalletTransaction.created_at >= today_start]

    payin_today = get_sum_amount(payin_filter_today)
    payin_charges= get_sum_charges(payin_filter_today)
    payin_gst= get_sum_gst(payin_filter_today)
    payin_settled=get_sum_settled(payin_filter_today)
    payout_today = get_sum_amount(payout_filter_today)

    # Yesterday (if date is provided)
    payin_yesterday = 0.0
    payout_yesterday = 0.0
    if selected_date:
        payin_yesterday = get_sum_amount([
            WalletTransaction.wallet_id == wallet_id,
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.status == 'success',
            WalletTransaction.created_at >= yesterday_start,
            WalletTransaction.created_at < today_start
        ])
        payout_yesterday = get_sum_amount([
            WalletTransaction.payout_wallet_id == payout_wallet_id,
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.status == 'success',
            WalletTransaction.created_at >= yesterday_start,
            WalletTransaction.created_at < today_start
        ])

    # Settled amount (all-time or filtered)
    settled_filter = [
        WalletTransaction.wallet_id == wallet_id,
        WalletTransaction.status == 'success',
        WalletTransaction.transaction_type == 'Settled'
    ]
    if today_start:
        settled_filter.append(WalletTransaction.created_at >= today_start)

    settled_amount_total = db.query(func.sum(WalletTransaction.settle_amount)).filter(*settled_filter).scalar() or 0.0

    # Total Transactions
    txn_filter = [
        and_(
            WalletTransaction.wallet_id == wallet_id,
            WalletTransaction.status == 'success',
        )
    ]
    txn_filter_payout = [
        and_(
            WalletTransaction.status == 'success',
            WalletTransaction.payout_wallet_id == payout_wallet_id
        )
    ]
    if today_start:
        txn_filter.append(WalletTransaction.created_at >= today_start)
        txn_filter_payout.append(WalletTransaction.created_at >= today_start)
    total_transactions = get_transaction_count(txn_filter)
    total_transactions_payout = get_transaction_count(txn_filter_payout)

    return {
        "wallet_balance": {
            "value": round(wallet_balance, 2),
            "trend": {"value": None, "isPositive": None}
        },
        "today_payin_volume": {
            "value": round(payin_today, 2),
            "trend": calculate_trend(payin_today, payin_yesterday) if selected_date else {"value": None, "isPositive": None}
        },
        "today_payin_charges": {
            "value": round(payin_charges, 2),
            "trend": calculate_trend(payin_charges, payin_yesterday) if selected_date else {"value": None,
                                                                                          "isPositive": None}
        },
        "today_payin_gst": {
            "value": round(payin_gst, 2),
            "trend": calculate_trend(payin_gst, payin_yesterday) if selected_date else {"value": None,
                                                                                          "isPositive": None}
        },

        "last_settled_amount": {
            "value": 0.0,
            "trend": {"value": None, "isPositive": True}
        },
        "overall_settled_amount": {
            "value": round(settled_amount_total, 2),
            "trend": {"value": None, "isPositive": None}
        },
        "payout_balance": {
            "value": round(payout_balance, 2),
            "trend": {"value": None, "isPositive": None}
        },
        "today_payout_volume": {
            "value": round(payout_today, 2),
            "trend": calculate_trend(payout_today, payout_yesterday) if selected_date else {"value": None, "isPositive": None}
        },
        "overall_payout_volume": {
            "value": round(payout_today + payout_yesterday, 2) if selected_date else round(payout_today, 2),
            "trend": calculate_trend(payout_today, payout_yesterday) if selected_date else {"value": None, "isPositive": None}
        },
        "total_transactions": {
            "value": total_transactions,
            "trend": {"value": None, "isPositive": None}
        },
        "total_transactions_payout": {
            "value": total_transactions_payout,
            "trend": {"value": None, "isPositive": None}
        },
        "date_used": selected_date.strftime("%Y-%m-%d") if selected_date else "Overall"
    }



class Timeframe(str, Enum):
    daily = "daily"
    weekly = "weekly"
    monthly = "monthly"
    quarterly = "quarterly"
    yearly = "yearly"


class ReportType(str, Enum):
    csv = "csv"
    pdf = "pdf"
    excel = "excel"




@router.get("/transaction-volume")
async def get_transaction_volume(
        timeframe: Timeframe = Timeframe.monthly,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Get transaction volume data (pay in vs pay out)"""
    end_date = datetime.now()

    if timeframe == Timeframe.daily:
        start_date = end_date - timedelta(days=1)
        group_by = "hour"
        group_format = "%Y-%m-%d %H:00:00"
    elif timeframe == Timeframe.weekly:
        start_date = end_date - timedelta(weeks=1)
        group_by = "day"
        group_format = "%Y-%m-%d"
    elif timeframe == Timeframe.monthly:
        start_date = end_date - relativedelta(weeks=2)  # Optional: more data
        group_by = "month"
        group_format = "%Y-%m"

    elif timeframe == Timeframe.quarterly:
        start_date = end_date - relativedelta(months=3)
        group_by = "month"
        group_format = "%Y-%m"
    else:  # yearly
        start_date = end_date - relativedelta(years=1)
        group_by = "month"
        group_format = "%Y-%m"

    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None

    # Pay In (credit)
    pay_in = db.query(
        func.date_format(WalletTransaction.created_at, group_format).label("period"),
        func.sum(WalletTransaction.amount).label("amount")
    ).filter(
        WalletTransaction.wallet_id == wallet_id,
        WalletTransaction.credit_debit == "credit",
        WalletTransaction.created_at >= start_date,
        WalletTransaction.created_at <= end_date
    ).group_by("period").all()

    # Pay Out (debit)
    pay_out = db.query(
        func.date_format(WalletTransaction.created_at, group_format).label("period"),
        func.sum(WalletTransaction.amount).label("amount")
    ).filter(
        WalletTransaction.payout_wallet_id == payout_wallet_id,
        WalletTransaction.credit_debit == "debit",
        WalletTransaction.created_at >= start_date,
        WalletTransaction.created_at <= end_date
    ).group_by("period").all()

    # Convert results to dict for fast lookup
    pay_in_dict = {p.period: float(p.amount) for p in pay_in}
    pay_out_dict = {p.period: float(p.amount) for p in pay_out}

    # Prepare response data
    data = []
    if timeframe == Timeframe.daily:
        for hour in range(24):
            hour_start = end_date.replace(hour=hour, minute=0, second=0, microsecond=0)
            key = hour_start.strftime(group_format)
            data.append({
                "name": hour_start.strftime("%H:00"),
                "payIn": pay_in_dict.get(key, 0.0),
                "payOut": pay_out_dict.get(key, 0.0)
            })
    elif timeframe in [Timeframe.weekly, Timeframe.monthly]:
        for day in range((end_date - start_date).days + 1):
            day_date = start_date + timedelta(days=day)
            key = day_date.strftime(group_format)
            data.append({
                "name": day_date.strftime("%b %d"),
                "payIn": pay_in_dict.get(key, 0.0),
                "payOut": pay_out_dict.get(key, 0.0)
            })
    elif timeframe == Timeframe.monthly:
        months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month) + 1
        for month in range(months):
            month_date = start_date + relativedelta(months=month)
            key = month_date.strftime(group_format)
            data.append({
                "name": month_date.strftime("%b"),
                "payIn": pay_in_dict.get(key, 0.0),
                "payOut": pay_out_dict.get(key, 0.0)
            })


    else:  # quarterly or yearly
        months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month) + 1
        for month in range(months):
            month_date = start_date + relativedelta(months=month)
            key = month_date.strftime(group_format)
            data.append({
                "name": month_date.strftime("%b"),  # Only Month (e.g., Jan, Feb)
                "payIn": pay_in_dict.get(key, 0.0),
                "payOut": pay_out_dict.get(key, 0.0)
            })

    return {"data": data}




@router.get("/success-rate")
async def get_success_rate(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Get transaction success rate data"""
    # Query transaction status counts
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None
    status_counts = db.query(
        WalletTransaction.status,
        func.count(WalletTransaction.id).label("count")
    ).filter(
        WalletTransaction.wallet_id == wallet_id
    ).group_by(WalletTransaction.status).all()

    total = sum(sc.count for sc in status_counts)
    if total == 0:
        return {"data": []}

    data = [
        {"name": "Success",
         "value": round(next((sc.count for sc in status_counts if sc.status == "success"), 0) / total * 100, 2)},
        {"name": "Failed",
         "value": round(next((sc.count for sc in status_counts if sc.status == "failed"), 0) / total * 100, 2)},
        {"name": "Pending",
         "value": round(next((sc.count for sc in status_counts if sc.status == "pending"), 0) / total * 100, 2)}
    ]

    return {"data": data}


@router.get("/transaction-types")
async def get_transaction_types(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Get transaction type distribution data"""
    # Query payment method counts
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None
    method_counts = db.query(
        WalletTransaction.payIn_mode,
        func.count(WalletTransaction.id).label("count")
    ).filter(
        WalletTransaction.wallet_id == wallet_id,
        WalletTransaction.credit_debit == "credit"
    ).group_by(WalletTransaction.payIn_mode).all()

    total = sum(mc.count for mc in method_counts)
    if total == 0:
        return {"data": []}

    data = [
        {"name": mc.payIn_mode or "Other", "value": round(mc.count / total * 100, 2)}
        for mc in method_counts
    ]

    return {"data": data}


@router.get("/export-report")
async def export_report(
        report_type: ReportType,
        timeframe: Timeframe = Timeframe.monthly,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Export transaction report in various formats"""
    end_date = datetime.now()

    if timeframe == Timeframe.daily:
        start_date = end_date - timedelta(days=1)
    elif timeframe == Timeframe.weekly:
        start_date = end_date - timedelta(weeks=1)
    elif timeframe == Timeframe.monthly:
        start_date = end_date - relativedelta(months=1)
    elif timeframe == Timeframe.quarterly:
        start_date = end_date - relativedelta(months=3)
    else:  # yearly
        start_date = end_date - relativedelta(years=1)

    # Query transactions
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None
    transactions = db.query(WalletTransaction).filter(
        WalletTransaction.wallet_id == wallet_id,
        WalletTransaction.created_at >= start_date,
        WalletTransaction.created_at <= end_date
    ).all()

    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found for the selected timeframe")

    # Convert to DataFrame
    data = [{
        "Order ID":txn.order_id,
        "Date": txn.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "Type": txn.transaction_type.value if txn.transaction_type else "",
        "Credit/Debit": txn.credit_debit,
        "Amount": txn.amount,
        "Settle Amount": txn.settle_amount,
        "GST":txn.gst,
        "txn ID": txn.txn_id or "",
        "Payment Method": txn.payIn_mode or "",
        "Status": txn.status,

    } for txn in transactions]

    df = pd.DataFrame(data)

    # Export based on format
    if report_type == ReportType.csv:
        output = BytesIO()
        df.to_csv(output, index=False)
        output.seek(0)
        return StreamingResponse(
            output,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=transactions_{timeframe}_{end_date.date()}.csv"
            }
        )
    elif report_type == ReportType.excel:
        output = BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, index=False, sheet_name='Transactions')
        output.seek(0)
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=transactions_{timeframe}_{end_date.date()}.xlsx"
            }
        )
    else:  # PDF - would need additional libraries like reportlab
        raise HTTPException(status_code=400, detail="PDF export not implemented yet")


@router.get("/available-reports")
async def get_available_reports():
    """Get list of available report types"""
    return {
        "reports": [
            {
                "title": "Monthly Transaction Summary",
                "description": "Complete details of all your transactions in the current month",
                "type": "CSV",
            },
            {
                "title": "Payment Method Analysis",
                "description": "Breakdown of transaction volume by payment method",
                "type": "PDF",
            },
            {
                "title": "Transaction Success Rate",
                "description": "Detailed analysis of transaction success rates and failures",
                "type": "Excel",
            },
            {
                "title": "Financial Statement",
                "description": "Monthly financial statement including fees and settlements",
                "type": "PDF",
            },
        ]
    }

# apiDocs


# --------------------------
# GET single merchant credential
# --------------------------
@router.get("/merchant_credentials", response_model=ApiMerchantCredentialSchema)
def get_my_merchant_credentials(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    credential = db.query(ApiMerchantCredential).filter_by(user_id=current_user.id).first()
    if not credential:
        raise HTTPException(status_code=404, detail="Merchant credentials not found")
    return credential

# --------------------------
# GET single Web IP info
# --------------------------
@router.get("/webIp", response_model=WebIp)
def get_my_company_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    document = db.query(CompanyDocument).filter_by(user_id=current_user.id).first()
    if not document:
        return WebIp(website_url=None, ip_address=None)  # Or raise HTTPException
    return document

# --------------------------
# PUT to regenerate or create credentials
# --------------------------
@router.put("/merchant_credentials/regenerate", response_model=ApiMerchantCredentialSchema)
def regenerate_or_create_merchant_credentials(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    def generate_prefixed_uuid(prefix="gurutva-", length=36):
        return (prefix + str(uuid4()))[:length]

    credential = db.query(ApiMerchantCredential).filter_by(user_id=current_user.id).first()

    if not credential:
        credential = ApiMerchantCredential(
            user_id=current_user.id,
            client_id=generate_prefixed_uuid(),
            secret_key=generate_prefixed_uuid(),
            salt_key1=generate_prefixed_uuid(),
            salt_key2=generate_prefixed_uuid(),
            salt_key3=generate_prefixed_uuid(),
            mid="MID-" + str(uuid4())[:30]
        )
        db.add(credential)
    else:
        credential.client_id = generate_prefixed_uuid()
        credential.secret_key = generate_prefixed_uuid()
        credential.salt_key1 = generate_prefixed_uuid()
        credential.salt_key2 = generate_prefixed_uuid()
        credential.salt_key3 = generate_prefixed_uuid()

    db.commit()
    db.refresh(credential)

    return credential


@router.put("/merchant_credentials/update_webhook", response_model=ApiMerchantCredentialSchema)
def update_webhook(
        payload: UpdateWebhookSchema,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    credential = db.query(ApiMerchantCredential).filter_by(user_id=current_user.id).first()

    if not credential:
        raise HTTPException(status_code=404, detail="Merchant credentials not found")

    credential.webhook = payload.webhook
    db.commit()
    db.refresh(credential)

    return credential

@router.get("/providers", response_model=List[ApiProvider])
def get_providers_merchants(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    merchant_links = (
        db.query(ApiMerchantSetup)
        .filter(ApiMerchantSetup.user_id == current_user.id)
        .offset(skip)
        .limit(limit)
        .all()
    )

    result = []
    for m in merchant_links:
        result.append(ApiProvider(
            id=m.id,
            provider_name=m.provider.provider_name if m.provider else None,
            created_at=m.created_at,
            payIn_upi_charges=m.payIn_upi_charges,
            payIn_credit_card_charges=m.payIn_credit_card_charges,
            debit_card_charges=m.payIn_debit_card_charges,
            payIn_wallet_charges=m.payIn_wallet_charges,
            payIn_other_charges=m.payIn_other_charges,
            payOut_neft_charges=m.payOut_neft_charges,
            payOut_upi_charges=m.payOut_upi_charges,
            payOut_imps_charges=m.payOut_imps_charges,
            payOut_rtgs_charges=m.payOut_rtgs_charges,
            payOut_other_charges=m.payOut_other_charges,
        ))

    return result  # Returns [] if no records found

@router.post("/seed-wallet-transactions")
def seed_wallet_transactions(db: Session = Depends(get_db)):
    now = datetime.now()
    statuses = ["success", "pending", "failed"]
    credit_debits = ["credit", "debit"]

    records = []

    for month_delta in range(3):  # last 3 months
        for i in range(4):  # 4 records each month
            created_at = now - timedelta(days=(month_delta * 30 + i * 2))

            status = statuses[i % len(statuses)]
            credit_debit = credit_debits[i % len(credit_debits)]
            transaction_type = TransactionTypeEnum.PayIn if credit_debit == "credit" else TransactionTypeEnum.PayOut

            record = WalletTransaction(
                wallet_id=1,
                payout_wallet_id=1,
                transaction_type=transaction_type,
                credit_debit=credit_debit,
                order_id=f"ORD{month_delta}{i:02}",
                order_token=f"TOKEN{month_delta}{i:02}",
                payIn_mode="UPI",
                status=status,
                customer_id=1,
                product_id=1,
                amount=1000 + i * 100,
                settle_amount=900 + i * 90,
                balance_amount=100 + i * 10,
                gst=18.0,
                reference_id=f"REF{month_delta}{i:02}",
                txn_id=f"TXN{month_delta}{i:02}",
                description=f"Test transaction {month_delta}-{i}",
                created_at=created_at
            )
            records.append(record)

    db.add_all(records)
    db.commit()

    return {"message": "✅ Seeded 12 WalletTransaction records successfully."}