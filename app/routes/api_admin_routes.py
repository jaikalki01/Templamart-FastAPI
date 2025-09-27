from datetime import timedelta
from io import BytesIO
from typing import Dict, List

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, HTTPException, Depends, Request, Query
from sqlalchemy.orm import Session, joinedload
from starlette import status
from starlette.responses import RedirectResponse, JSONResponse, StreamingResponse
from starlette.status import HTTP_303_SEE_OTHER

from app.models.models import *
from app.schemas.admin_schemas import *
from app.crud.admin_crud import *
from app.utils.authenticate import admin_required, get_current_user, login_required
from app.utils.database import get_db
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, and_, desc
import pandas as pd
router = APIRouter()

# merchants.py



@router.get("/merchants", response_model=List[Merchant])
def get_merchants(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:  # Admin role
        raise HTTPException(status_code=403, detail="Permission denied")

    merchants = db.query(User).filter(User.role == 2).all()  # Merchant role
    return [
        {
            "id": merchant.user_token,
            "name": merchant.full_name,
            "email": merchant.email,
            "status": "active" if merchant.kyc_verified else "suspended",
            "kycStatus": "active" if merchant.kyc_verified else "suspended",
            "bankac": [
                {"bank_name": acc.bank_name, "approval": acc.approval}
                for acc in merchant.bank_accounts
            ],
            "joinedDate": str(merchant.created_at.isoformat()),
            "wallet": merchant.wallet.balance if merchant.wallet else 0,
            "payoutwallet": merchant.payout_wallet.balance if merchant.payout_wallet else 0,
            "transactionVolume": 0
                #sum(
                #txn.amount for txn in merchant.wallet.wallet_transactions
               ##) if merchant.wallet.wallet_transactions else 0
        }
        for merchant in merchants
    ]


@router.post("/merchants", response_model=Merchant)
def create_merchant(
        merchant: MerchantCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    # Create merchant logic here
    new_merchant = User(
        password="Jaikalki@1234",
        username=merchant.username,
        full_name=merchant.name,
        email=merchant.email,
        role=2,  # Merchant role
        #is_active=False,
        kyc_verified=False
    )
    db.add(new_merchant)
    db.commit()
    db.refresh(new_merchant)

    return {
        "id": new_merchant.user_token,
        "name": new_merchant.full_name,
        "email": new_merchant.email,
        "status": "pending",
        "kycStatus": False,
        "bankac": [],
        "joinedDate": new_merchant.created_at.isoformat(),
        "wallet": 0,
        "payoutwallet": 0,
        "transactionVolume": 0
    }








@router.patch("/merchants/{merchant_id}/approve")
async def approve_merchant(
        merchant_id: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:  # Admin role
        raise HTTPException(status_code=403, detail="Permission denied")

    merchant = db.query(User).filter(User.user_token == merchant_id).first()
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")

    merchant.is_active = True
    merchant.kyc_verified = True
    db.commit()

    return {
        "id": merchant.user_token,
        "name": merchant.full_name,
        "email": merchant.email,
        "status": "active",
        "kycStatus": True,
        "bankac": [
            {"bank_name": acc.bank_name, "approval": acc.approval}
            for acc in merchant.bank_accounts
        ],
        "joinedDate": merchant.created_at.isoformat(),
        "wallet": merchant.wallet.balance if merchant.wallet else 0,
        "payoutwallet": merchant.payout_wallet.balance if merchant.payout_wallet else 0,
        "transactionVolume": sum(
            txn.amount for txn in merchant.wallet_transactions
            if txn.credit_debit == "credit" and txn.status == "success"
        ) if merchant.wallet_transactions else 0
    }


@router.patch("/merchants/{merchant_id}/reject")
async def reject_merchant(
        merchant_id: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    merchant = db.query(User).filter(User.user_token == merchant_id).first()
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")

    merchant.is_active = False
    merchant.kyc_verified = False
    db.commit()

    return {
        "id": merchant.user_token,
        "name": merchant.full_name,
        "email": merchant.email,
        "status": "suspended",
        "kycStatus": False,
        "bankac": [
            {"bank_name": acc.bank_name, "approval": acc.approval}
            for acc in merchant.bank_accounts
        ],
        "joinedDate": merchant.created_at.isoformat(),
        "wallet": merchant.wallet.balance if merchant.wallet else 0,
        "payoutwallet": merchant.payout_wallet.balance if merchant.payout_wallet else 0,
        "transactionVolume": sum(
            txn.amount for txn in merchant.wallet_transactions
            if txn.credit_debit == "credit" and txn.status == "success"
        ) if merchant.wallet_transactions else 0
    }


@router.delete("/merchants/{merchant_id}")
async def delete_merchant(
        merchant_id: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    merchant = db.query(User).filter(User.user_token == merchant_id).first()
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")

    db.delete(merchant)
    db.commit()
    return {"message": "Merchant deleted successfully"}


@router.get("/merchants_lit")
def get_merchant_list(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not current_user.role == 3:
        raise HTTPException(status_code=400, detail="Permission Denied")

    users = db.query(User).filter(User.role == 2).all()
    result = []

    for user in users:
        # Calculate transaction volume
        transaction_volume = 0.0

        # Determine status and KYC status
        status = "active" if user.kyc_verified else "pending"
        kyc_status = (
            "approved"
            if user.company_docs and len(user.company_docs) > 0 and user.company_docs[0].approval
            else "pending"
        )

        user_data = {
            "id": user.user_token,
            "name": user.full_name,
            "email": user.email,
            "username":user.username,
            "phone_number":user.phone_number,
            "status": status,
            "kycStatus": kyc_status,
            "bankac": [
                {"bank_name": b.bank_name, "approval": b.approval}
                for b in user.bank_accounts
            ] if user.bank_accounts else [{"bank_name": "pending", "approval": False}],

            "joinedDate": user.created_at.strftime("%d %b %Y") if user.created_at else datetime.now().strftime(
                "%d %b %Y"),

            #"joinedDate": user.created_at.isoformat() if user.created_at else datetime.now().isoformat(),
            "wallet": float(user.wallet.balance) if user.wallet else 0.0,
            "payoutwallet": float(user.payout_wallet.balance) if user.payout_wallet else 0.0,
            "transactionVolume": float(transaction_volume)
        }
        result.append(user_data)

    return {"users": result}



@router.get("/merchants/{merchant_id}", response_model=MerchantProfileOut)
async def get_merchant_profile(
        merchant_id: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Merchant not found")

    payin_volume = db.query(func.coalesce(func.sum(WalletTransaction.amount), 0.0)).filter(
        WalletTransaction.wallet_id == user.wallet.id,
        WalletTransaction.transaction_type == TransactionTypeEnum.PayIn,
        WalletTransaction.status == "success"
    ).scalar() if user.wallet else 0.0

    payout_volume = db.query(func.coalesce(func.sum(WalletTransaction.amount), 0.0)).filter(
        WalletTransaction.payout_wallet_id == user.payout_wallet.id,
        WalletTransaction.transaction_type == TransactionTypeEnum.PayOut,
        WalletTransaction.status == "success"
    ).scalar() if user.payout_wallet else 0.0

    transaction_volume = float(payin_volume + payout_volume)
    status = "active" if user.kyc_verified else "pending"
    first_doc = user.company_docs[0] if user.company_docs else None
    kyc_status = "approved" if first_doc and first_doc.approval else "pending"

    return {
        "id": user.user_token,
        "name": user.full_name,
        "email": user.email,
        "status": status,
        "kycStatus": kyc_status,
        "joinedDate": user.created_at.strftime("%d %b %Y") if user.created_at else datetime.now().strftime("%d %b %Y"),
        "wallet": float(user.wallet.balance) if user.wallet else 0.0,
        "payoutwallet": float(user.payout_wallet.balance) if user.payout_wallet else 0.0,
        "transactionVolume": transaction_volume,

        "bankAccounts": [
            {
                "id": b.id,
                #"user_id": b.user_id,
                "bank_name": b.bank_name,
                "account_holder_name": b.account_holder_name,
                "account_number": b.account_number,
                "ifsc_code": b.ifsc_code,
                "bank_branch": b.bank_branch,
                "account_type": b.account_type,
                "bank_address": b.bank_address,
                "is_primary": b.is_primary,
                "approval": b.approval
            } for b in user.bank_accounts
        ] if user.bank_accounts else [],


        "companyDocs": {
                "business_type": first_doc.business_type ,
                "gst_no": first_doc.gst_no,
                "moa": first_doc.moa,
                "aoa": first_doc.aoa,
                "coi_certificate": first_doc.coi_certificate,
                "gst_certificate": first_doc.gst_certificate,
                "company_pan_img": first_doc.company_pan_img,
                "coi_number": first_doc.coi_number,
                "company_pan": first_doc.company_pan,

                "rent_agreement_or_electricity": first_doc.rent_agreement_or_electricity,
                "board_resolution": first_doc.board_resolution,
                "criminal_undertaking": first_doc.criminal_undertaking,
                "cancel_cheque": first_doc.cancel_cheque,
                "bank_statement": first_doc.bank_statement,
                "bou_doc": first_doc.bou_doc,

                "company_name": first_doc.company_name,
                "website_url": first_doc.website_url,
                "ip_address": first_doc.ip_address,
                "cin_no": first_doc.cin_no,
                "company_email": first_doc.company_email,
                "company_contact_number": first_doc.company_contact_number,

                "company_policy_url": first_doc.company_policy_url,
                "terms_policy_url": first_doc.terms_policy_url,
                "refund_policy_url": first_doc.refund_policy_url,
                "privacy_policy_url": first_doc.privacy_policy_url,
                "shipping_policy_url": first_doc.shipping_policy_url,

                "approval": first_doc.approval
                    } if first_doc else None,

        "directors": [
            {
                "id": d.id,
                #"user_id": d.user_id,
                "director_name": d.director_name,
                "director_pan": d.director_pan,
                "director_aadhaar": d.director_aadhaar,
                "director_aadhaar_img": d.director_aadhaar_img,
                "director_pan_img": d.director_pan_img,
                "member_type": d.member_type,
                "share": d.director_share,
                "approval": d.approval
            } for d in user.company_director
        ] if user.company_director else [],


        "apiMerchantCredential": {
            "client_id": user.api_merchants_credential.client_id,
            "secret_key": user.api_merchants_credential.secret_key,
            "salt_key1": user.api_merchants_credential.salt_key1,
            "salt_key2": user.api_merchants_credential.salt_key2,
            "salt_key3": user.api_merchants_credential.salt_key3,
        } if user.api_merchants_credential else None,

        "ticketSizes": [
            {
                "size": t.size,
                "created_at": t.created_at.strftime("%d %b %Y")
            } for t in user.ticket_sizes
        ] if user.ticket_sizes else [],


    }


# api_providers.py


@router.get("/providers", response_model=List[ApiProvider])
def get_providers(
        skip: int = 0,
        limit: int = 100,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:  # Admin role
        raise HTTPException(status_code=403, detail="Permission denied")

    providers = db.query(ApiProviderSetup).offset(skip).limit(limit).all()
    return providers


@router.post("/providers", response_model=ApiProvider)
def create_provider(
        provider: ApiProviderCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    db_provider = ApiProviderSetup(**provider.dict())
    db.add(db_provider)
    db.commit()
    db.refresh(db_provider)
    return db_provider


@router.put("/providers/{provider_id}", response_model=ApiProvider)
def update_provider(
        provider_id: int,
        provider: ApiProviderUpdate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    db_provider = db.query(ApiProviderSetup).filter(ApiProviderSetup.id == provider_id).first()
    if not db_provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    for key, value in provider.dict(exclude_unset=True).items():
        setattr(db_provider, key, value)

    db.commit()
    db.refresh(db_provider)
    return db_provider


@router.delete("/providers/{provider_id}")
def delete_provider(
        provider_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    db_provider = db.query(ApiProviderSetup).filter(ApiProviderSetup.id == provider_id).first()
    if not db_provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    db.delete(db_provider)
    db.commit()
    return {"message": "Provider deleted successfully"}




@router.get("/api-merchants/{user_id}", response_model=List[ApiMerchant])
def get_api_merchants(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:  # Admin role
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    api_merchants = db.query(ApiMerchantSetup).filter(ApiMerchantSetup.user_id == user.id).all()
    if not api_merchants:
        raise HTTPException(status_code=404, detail="API merchant setup not found")

    result = []
    for api_merchant in api_merchants:
        provider_name = api_merchant.provider.provider_name if api_merchant.provider else "Unknown"
        result.append(ApiMerchant(
            id=api_merchant.id,
            provider_id=api_merchant.provider_id,
            payIn_upi_charges=api_merchant.payIn_upi_charges,
            payIn_credit_card_charges=api_merchant.payIn_credit_card_charges,
            payIn_debit_card_charges=api_merchant.payIn_debit_card_charges,
            payIn_wallet_charges=api_merchant.payIn_wallet_charges,
            payIn_other_charges=api_merchant.payIn_other_charges,
            payOut_neft_charges=api_merchant.payOut_neft_charges,
            payOut_upi_charges=api_merchant.payOut_upi_charges,
            payOut_imps_charges=api_merchant.payOut_imps_charges,
            payOut_rtgs_charges=api_merchant.payOut_rtgs_charges,
            payOut_other_charges=api_merchant.payOut_other_charges,
            provider_name=provider_name,
            created_at=api_merchant.created_at,
        ))

    return result


@router.post("/api-merchants/{user_id}/{provider_id}", response_model=List[ApiMerchant])
def create_api_merchant(
        user_id: str,
        provider_id:int,
        api_merchant: ApiMerchantCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    api_merchants_access = db.query(ApiMerchantSetup).filter(and_(ApiMerchantSetup.user_id==user.id,ApiMerchantSetup.provider_id == provider_id)).first()
    if api_merchants_access:
        raise HTTPException(status_code=404, detail="This Provider already Existed")
    # Create new merchant setup
    db_api_merchant = ApiMerchantSetup(
        **api_merchant.dict(),
        user_id=user.id
    )
    db.add(db_api_merchant)
    db.commit()
    db.refresh(db_api_merchant)

    # Return updated list
    api_merchants = db.query(ApiMerchantSetup).filter(ApiMerchantSetup.user_id == user.id).all()
    return [
        ApiMerchant(
            id=merchant.id,
            provider_id=merchant.provider_id,
            payIn_upi_charges=merchant.payIn_upi_charges,
            payIn_credit_card_charges=merchant.payIn_credit_card_charges,
            payIn_debit_card_charges=merchant.payIn_debit_card_charges,
            payIn_wallet_charges=merchant.payIn_wallet_charges,
            payIn_other_charges=merchant.payIn_other_charges,
            payOut_neft_charges=merchant.payOut_neft_charges,
            payOut_upi_charges=merchant.payOut_upi_charges,
            payOut_imps_charges=merchant.payOut_imps_charges,
            payOut_rtgs_charges=merchant.payOut_rtgs_charges,
            payOut_other_charges=merchant.payOut_other_charges,
            provider_name=merchant.provider.provider_name if merchant.provider else "Unknown",
            created_at=merchant.created_at
        )
        for merchant in api_merchants
    ]


@router.put("/api-merchants/{user_id}/{merchant_id}/{provider_id}", response_model=List[ApiMerchant])
def update_api_merchant(
        user_id: str,
        merchant_id: int,
        provider_id:int,
        api_merchant: ApiMerchantUpdate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db_api_merchant = db.query(ApiMerchantSetup).filter(
        ApiMerchantSetup.id == merchant_id,
        ApiMerchantSetup.user_id == user.id, ApiMerchantSetup.provider_id==provider_id
    ).first()

    if not db_api_merchant:
        raise HTTPException(status_code=404, detail="API merchant setup not found")

    # Update only provided fields
    for key, value in api_merchant.dict(exclude_unset=True).items():
        setattr(db_api_merchant, key, value)

    db.commit()
    db.refresh(db_api_merchant)

    # Return updated list of API merchants for the user

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "success",
            "message": "API merchant updated successfully"
        }
    )

@router.delete("/api-merchants/{user_id}/{id}", response_model=List[ApiMerchant])
def delete_api_merchant(
    user_id: str,
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db_api_merchant = db.query(ApiMerchantSetup).filter(
        ApiMerchantSetup.id == id,
        ApiMerchantSetup.user_id == user.id
    ).first()

    if not db_api_merchant:
        raise HTTPException(status_code=404, detail="API merchant setup not found")

    db.delete(db_api_merchant)
    db.commit()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "success",
            "message": "API merchant deleted successfully"
        }
    )



@router.post("/users")
def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(or_(User.email == user_data.email,User.username==user_data.username,
                                 User.phone_number==user_data.phone_number) ).first():
        raise HTTPException(status_code=400, detail="User already registered")

    new_user = User(
        username=user_data.username,
        email=user_data.email,
        password=hash_password(user_data.password),
        full_name=user_data.full_name,
        phone_number=user_data.phone_number,
        user_token=str(uuid.uuid4()),
        role=2

    )

    db.add(new_user)
    db.flush()  # To get new_user.id before commit

    # Wallet
    new_wallet = Wallet(user_id=new_user.id, balance=0)
    new_payout_wallet = PayOutWallet(user_id=new_user.id, balance=0)

    db.add_all([new_wallet, new_payout_wallet])

    # Api Merchant Credentials

    new_api_cred = ApiMerchantCredential(
        user_id=new_user.id,
        client_id= str(uuid.uuid4()),
        secret_key= str(uuid.uuid4()),
        salt_key1= str(uuid.uuid4()),
        salt_key2= str(uuid.uuid4()),
        salt_key3= str(uuid.uuid4()),
        mid=str(uuid.uuid4()),
    )
    db.add(new_api_cred)

    db.commit()
    return {"status": "success", "message": "User created successfully"}


@router.put("/users/{user_id}/")
def update_user(user_id: str, update_data: UserUpdate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.user_token == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    for field, value in update_data.dict(exclude_unset=True).items():
        setattr(user, field, value)

    db.commit()
    return {"status": "success", "message": "User updated successfully"}



@router.patch("/merchants/{merchant_id}/status")
def update_merchant_status(
    merchant_id: str,
    request: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)  # ensure only admin can do this
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")


    if request.status not in ["active", "inactive"]:
        raise HTTPException(status_code=400, detail="Invalid status value")

    user.kyc_verified = True if request.status =="active" else False
    db.commit()

    return JSONResponse(status_code=200, content={
        "message": "Merchant status updated",

        "status": "active" if user.kyc_verified==True else "inactive"
    })


# --- Update Merchant KYC Status ---
@router.patch("/merchants/{merchant_id}/kyc-status")
def update_merchant_kyc_status(
    merchant_id: str,
    request: KycStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    company_docs= db.query(CompanyDocument).filter(CompanyDocument.user_id == user.id).first()
    if not company_docs:
        raise HTTPException(status_code=404, detail="Company Documents not found")

    if request.kycStatus not in ["approved", "pending"]:
        raise HTTPException(status_code=400, detail="Invalid KYC status")

    company_docs.approval = True if request.kycStatus =="approved" else False
    db.commit()

    return JSONResponse(status_code=200, content={
        "message": "Merchant KYC status updated",

        "kyc_status": "approved" if company_docs.approval =="approved" else "pending"
    })

# PATCH: Update Director Approval
@router.patch("/directors/{director_id}/approval")
def update_director_approval(
    director_id: int,
    request: ApprovalUpdateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    director = db.query(CompanyDirector).filter(
        CompanyDirector.id == director_id
    ).first()

    if not director:
        raise HTTPException(status_code=404, detail="Director not found")

    director.approval = request.approval
    db.commit()

    return JSONResponse(status_code=200, content={
        "message": "Director approval status updated",

        "approval": director.approval
    })


# PATCH: Update Bank Account Approval
@router.patch("/bank-accounts/{bank_id}/approval")
def update_bank_approval(
    bank_id: int,
    request: ApprovalUpdateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    bank_account = db.query(UserBankAccount).filter(
        UserBankAccount.id == bank_id
    ).first()

    if not bank_account:
        raise HTTPException(status_code=404, detail="Bank account not found")

    bank_account.approval = request.approval
    db.commit()

    return JSONResponse(status_code=200, content={
        "message": "Bank account approval status updated",

        "approval": bank_account.approval
    })





@router.get("/wallet-stats")
def get_all_wallet_stats_dashboard(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    date: Optional[str] = Query(None, description="Filter data by date (YYYY-MM-DD)")
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    now = datetime.now(india_tz)

    if date:
        try:
            selected_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

        selected_day_start = datetime(selected_date.year, selected_date.month, selected_date.day)
        selected_day_end = selected_day_start + timedelta(days=1)
        previous_day_start = selected_day_start - timedelta(days=1)
        previous_day_end = selected_day_start
    else:
        selected_day_start = None
        selected_day_end = None
        previous_day_start = None
        previous_day_end = None

    def calculate_trend(current: float, previous: float):
        if previous == 0 or previous is None:
            return {"value": None, "isPositive": None}
        change = ((current - previous) / previous) * 100
        return {"value": round(abs(change), 2), "isPositive": change >= 0}

    # Always calculated over all users
    wallet_balance = db.query(func.sum(Wallet.balance)).scalar() or 0.0
    payout_balance = db.query(func.sum(PayOutWallet.balance)).scalar() or 0.0

    # If date is passed, filter by date
    if selected_day_start:
        current_payin_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        charges_payin_volume = db.query(func.sum(WalletTransaction.balance_amount)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        gst_payin_volume = db.query(func.sum(WalletTransaction.gst)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        previous_payin_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.created_at >= previous_day_start,
            WalletTransaction.created_at < previous_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        current_payout_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        previous_payout_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.created_at >= previous_day_start,
            WalletTransaction.created_at < previous_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        settled_amount_total = db.query(func.sum(WalletTransaction.settle_amount)).filter(
            WalletTransaction.status == 'success',
            WalletTransaction.transaction_type == 'Settled',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
        ).scalar() or 0.0

        total_transactions = db.query(func.count(WalletTransaction.id)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0

        total_transactions_payout = db.query(func.count(WalletTransaction.id)).filter(
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.created_at >= selected_day_start,
            WalletTransaction.created_at < selected_day_end,
            WalletTransaction.status == 'success'
        ).scalar() or 0
    else:
        # No date: Overall totals
        current_payin_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        charges_payin_volume = db.query(func.sum(WalletTransaction.balance_amount)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        gst_payin_volume = db.query(func.sum(WalletTransaction.gst)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        previous_payin_volume = None
        previous_payout_volume = None

        current_payout_volume = db.query(func.sum(WalletTransaction.amount)).filter(
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        settled_amount_total = db.query(func.sum(WalletTransaction.settle_amount)).filter(
            WalletTransaction.transaction_type == 'Settled',
            WalletTransaction.status == 'success'
        ).scalar() or 0.0

        total_transactions = db.query(func.count(WalletTransaction.id)).filter(
            WalletTransaction.transaction_type == 'payin',
            WalletTransaction.status == 'success'
        ).scalar() or 0

        total_transactions_payout = db.query(func.count(WalletTransaction.id)).filter(
            WalletTransaction.transaction_type == 'payout',
            WalletTransaction.status == 'success'
        ).scalar() or 0

    return {
        "wallet_balance": {
            "value": round(wallet_balance, 2),
            "trend": {"value": None, "isPositive": None}
        },
        "today_payin_volume": {
            "value": round(current_payin_volume, 2),
            "trend": calculate_trend(current_payin_volume, previous_payin_volume) if date else {"value": None, "isPositive": None}
        },
        "charges_payin_volume": {
            "value": round(charges_payin_volume, 2),
            "trend": calculate_trend(charges_payin_volume, previous_payin_volume) if date else {"value": None, "isPositive": None}
        },
        "gst_payin_volume": {
            "value": round(gst_payin_volume, 2),
            "trend": calculate_trend(gst_payin_volume, previous_payin_volume) if date else {"value": None, "isPositive": None}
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
            "value": round(current_payout_volume, 2),
            "trend": calculate_trend(current_payout_volume, previous_payout_volume) if date else {"value": None, "isPositive": None}
        },
        "overall_payout_volume": {
            "value": round(current_payout_volume + (previous_payout_volume or 0), 2),
            "trend": calculate_trend(current_payout_volume, previous_payout_volume) if date else {"value": None, "isPositive": None}
        },
        "total_transactions": {
            "value": total_transactions,
            "trend": {"value": None, "isPositive": None}
        },
        "total_transactions_payout": {
            "value": total_transactions_payout,
            "trend": {"value": None, "isPositive": None}
        },
        "date_used": selected_date.strftime("%Y-%m-%d") if date else "overall"
    }

class MerchantPerformance(BaseModel):
    merchant_name: str
    volume: float
    percentage: float  # This will be calculated based on the highest volume




@router.get("/transactions", response_model=PaginatedTransactions)
def get_transactions_admin(
        page: int = Query(1, ge=1),
        limit: int = Query(10, le=5000),
        transaction_type: Optional[TransactionTypeEnum] = None,
        status: Optional[TransactionStatus] = None,
        #customer_id: Optional[int] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        search: Optional[str] = None,
        merchant_id:Optional[int] = None,
        db: Session = Depends(get_db),

        current_user: User = Depends(get_current_user)
):
    """
    Get paginated transactions with filters
    """
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    query = db.query(WalletTransaction)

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
    if merchant_id:
        query = query.filter(or_(WalletTransaction.wallet.has(user_id=merchant_id),
                             WalletTransaction.payout_wallet.has(user_id=merchant_id)),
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

"""@router.get("/transactions/chart")
def get_transaction_admin_chart(
    transaction_type: TransactionTypeEnum = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    group_by: str = Query("day"),
    db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if group_by == "day":
            results = (
                db.query(
                    func.date(WalletTransaction.created_at).label("date"),
                    func.sum(WalletTransaction.settle_amount).label("total_amount")
                )
                .filter(WalletTransaction.status == "success",
                    WalletTransaction.transaction_type == transaction_type,
                    WalletTransaction.created_at >= start_dt,
                    WalletTransaction.created_at <= end_dt
                )
                .group_by(func.date(WalletTransaction.created_at))
                .order_by(func.date(WalletTransaction.created_at))
                .all()
            )
            results_collection = (
                db.query(
                    func.date(WalletTransaction.created_at).label("date"),
                    func.sum(WalletTransaction.amount).label("total_amount")
                )
                .filter(WalletTransaction.status == "success",
                        WalletTransaction.transaction_type == transaction_type,
                        WalletTransaction.created_at >= start_dt,
                        WalletTransaction.created_at <= end_dt
                        )
                .group_by(func.date(WalletTransaction.created_at))
                .order_by(func.date(WalletTransaction.created_at))
                .all()
            )
            results_settled = (
                db.query(
                    func.date(TransactionSettled.settled_date).label("date"),
                    func.sum(TransactionSettled.amount).label("total_amount")
                )
                .filter(TransactionSettled.status == "success",

                        TransactionSettled.settled_date >= start_dt,
                        TransactionSettled.settled_date <= end_dt
                        )
                .group_by(func.date(TransactionSettled.settled_date))
                .order_by(func.date(TransactionSettled.settled_date))
                .all()
            )

            data = [
                {
                    "date": result.date.strftime("%Y-%m-%d"),
                    "total_amount": float(result.total_amount or 0)
                }
                for result in results
            ]

            return { "success": True, "data": data }

        return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported group_by value"})

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})"""

@router.get("/transactions/chart")
def get_transaction_admin_chart(
    transaction_type: TransactionTypeEnum = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    group_by: str = Query("day"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if group_by != "day":
            return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported group_by value"})

        data = {}

        if transaction_type == TransactionTypeEnum.PayIn:
            result_collection = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.amount).label("total_amount")
            ).filter(
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayIn',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            result_settle = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.settle_amount).label("total_amount")
            ).filter(
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayIn',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            data = {
                "PayIn": [
                    {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                    for row in result_collection
                ],
                "payin_settled": [
                    {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                    for row in result_settle
                ]
            }

        elif transaction_type == TransactionTypeEnum.Settled:
            results_settled = db.query(
                func.date(TransactionSettled.settled_date).label("date"),
                func.sum(TransactionSettled.amount).label("total_amount")
            ).filter(
                TransactionSettled.status == "success",
                TransactionSettled.settled_date >= start_dt,
                TransactionSettled.settled_date <= end_dt
            ).group_by(func.date(TransactionSettled.settled_date)).order_by(func.date(TransactionSettled.settled_date)).all()

            data = {
                "Settled": [
                    {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                    for row in results_settled
                ]
            }

        elif transaction_type == TransactionTypeEnum.PayOut:
            results = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.amount).label("total_amount")
            ).filter(
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayOut',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            data = {
                "PayOut": [
                    {"date": row.date.strftime("%Y-%m-%d"), "total_amount": float(row.total_amount or 0)}
                    for row in results
                ]
            }

        else:
            return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported transaction_type"})

        return {
            "success": True,
            "data": data
        }

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})






@router.get("/merchants-all", response_model=List[UserSummary])
def get_users_merchants( current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    users = db.query(User.id, User.full_name).filter(User.role==2).all()
    return users


"""@router.get("/merchant-performance", response_model=List[MerchantPerformance])
def get_merchant_performance(db: Session = Depends(get_db)):
    # This would typically come from your database
    # Here's a mock implementation - replace with actual query

    # Example: Get last 30 days merchant transaction volumes
    end_date = datetime.now(india_tz)
    start_date = end_date - timedelta(days=30)

    # Mock data - replace with actual database query
    # In a real implementation, you would query something like:
    results = db.query(
        User.full_name,
        func.sum(User.wallet.balance).label('volume')
    ).join(Wallet)\
     .filter(Transaction.created_at >= start_date)\
     .filter(Transaction.created_at <= end_date)\
     .group_by(Merchant.name)\
     .order_by(func.sum(Transaction.amount).desc())\
     .limit(5)\
     .all()

    mock_merchants = [
        {"merchant_name": "Acme Corp", "volume": 780000},
        {"merchant_name": "GlobalTech", "volume": 620000},
        {"merchant_name": "QuickCommerce", "volume": 450000},
        {"merchant_name": "TechGiant", "volume": 380000},
        {"merchant_name": "DataSystems", "volume": 240000},
    ]

    # Calculate percentages based on the highest volume
    if not mock_merchants:
        return []

    max_volume = max(m['volume'] for m in mock_merchants)

    response = []
    for merchant in mock_merchants:
        response.append({
            "merchant_name": merchant["merchant_name"],
            "volume": merchant["volume"],
            "percentage": (merchant["volume"] / max_volume) * 100
        })

    return response

"""
@router.get("/merchant-performance", response_model=List[MerchantPerformance])
def get_merchant_performance(db: Session = Depends(get_db)):
    # Query top 5 users based on their wallet balance
    results = (
        db.query(
            User.full_name.label("merchant_name"),
            Wallet.balance.label("volume")
        )
        .join(Wallet, Wallet.user_id == User.id)
        .filter(User.role == 2, User.kyc_verified == True)
        .order_by(desc(Wallet.balance))
        .limit(5)
        .all()
    )

    # Calculate percentage based on top wallet
    if not results:
        return []

    max_volume = results[0].volume or 1  # Avoid division by zero

    response = []
    for r in results:
        response.append({
            "merchant_name": r.merchant_name,
            "volume": r.volume,
            "percentage": (r.volume / max_volume) * 100
        })

    return response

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
async def get_transaction_admin_volume(
        timeframe: Timeframe = Timeframe.monthly,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    """Get transaction volume data (pay in vs pay out)"""
    end_date = datetime.now(india_tz)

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
        WalletTransaction.status == "success",
        WalletTransaction.credit_debit == "credit",
        WalletTransaction.created_at >= start_date,
        WalletTransaction.created_at <= end_date
    ).group_by("period").all()

    # Pay Out (debit)
    pay_out = db.query(
        func.date_format(WalletTransaction.created_at, group_format).label("period"),
        func.sum(WalletTransaction.amount).label("amount")
    ).filter(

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
async def get_success_admin_rate(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Get transaction success rate data"""
    # Query transaction status counts
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None
    status_counts = db.query(
        WalletTransaction.status,
        func.count(WalletTransaction.id).label("count")
    ).filter(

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
async def get_transaction_admin_types(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """Get transaction type distribution data"""
    # Query payment method counts
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    payout_wallet = db.query(PayOutWallet).filter(PayOutWallet.user_id == current_user.id).first()

    wallet_id = wallet.id if wallet else None
    payout_wallet_id = payout_wallet.id if payout_wallet else None
    method_counts = db.query(
        WalletTransaction.payIn_mode,
        func.count(WalletTransaction.id).label("count")
    ).filter(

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
async def export_report_admin(
        report_type: ReportType,
        timeframe: Timeframe = Timeframe.monthly,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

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

        WalletTransaction.created_at >= start_date,
        WalletTransaction.created_at <= end_date
    ).order_by(desc(WalletTransaction.id)).all()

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
async def get_available_admin_reports():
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



class PasswordUpdateRequest(BaseModel):
    password: constr(min_length=6)

@router.post("/set-password/{merchant_id}")
def set_merchant_password(
    merchant_id: str,
    request: PasswordUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Check if user is admin
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Merchant not found")

    # Hash the password
    hashed_password = hash_password(request.password)

    user.password = hashed_password
    db.commit()

    return {"message": "Password updated successfully"}

@router.get("/user-transactions", response_model=PaginatedTransactions)
def get_transactions_user(
        page: int = Query(1, ge=1),
        limit: int = Query(10, le=1000),
        transaction_type: Optional[TransactionTypeEnum] = None,
        status: Optional[TransactionStatus] = None,
        merchant_id: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        search: Optional[str] = None,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    """
    Get paginated transactions with filters
    """
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")
    user = db.query(User).filter(User.user_token==merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")
    query = db.query(WalletTransaction).filter(
        WalletTransaction.wallet.has(user_id=user.id)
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

"""@router.get("/transactions-user/chart")
def get_transaction_chart_user(
    transaction_type: TransactionTypeEnum = Query(...),
    merchant_id: Optional[str] = None,
    start_date: str = Query(...),
    end_date: str = Query(...),
    group_by: str = Query("day"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)

):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")
    user = db.query(User).filter(User.user_token==merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if group_by == "day":
            results = (
                db.query(
                    func.date(WalletTransaction.created_at).label("date"),
                    func.sum(WalletTransaction.settle_amount).label("total_amount")
                )
                .filter(WalletTransaction.wallet.has(user_id=user.id),
                        WalletTransaction.status == "success",
                    WalletTransaction.transaction_type == transaction_type,
                    WalletTransaction.created_at >= start_dt,
                    WalletTransaction.created_at <= end_dt
                )
                .group_by(func.date(WalletTransaction.created_at))
                .order_by(func.date(WalletTransaction.created_at))
                .all()
            )

            data = [
                {
                    "date": result.date.strftime("%Y-%m-%d"),
                    "total_amount": float(result.total_amount or 0)
                }
                for result in results
            ]

            return { "success": True, "data": data }

        return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported group_by value"})

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})"""
@router.get("/transactions-user/chart")
def get_transaction_chart_user(
    transaction_type: TransactionTypeEnum = Query(...),
    merchant_id: Optional[str] = None,
    start_date: str = Query(...),
    end_date: str = Query(...),
    group_by: str = Query("day"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if group_by != "day":
            return JSONResponse(status_code=400, content={"success": False, "message": "Unsupported group_by value"})

        if transaction_type == TransactionTypeEnum.PayIn:
            # Collection (amount)
            result_collection = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.amount).label("total_amount")
            ).filter(
                WalletTransaction.wallet.has(user_id=user.id),
                WalletTransaction.status == "success",
                WalletTransaction.transaction_type == 'PayIn',
                WalletTransaction.created_at >= start_dt,
                WalletTransaction.created_at <= end_dt
            ).group_by(func.date(WalletTransaction.created_at)).order_by(func.date(WalletTransaction.created_at)).all()

            # Settled (settle_amount)
            result_settle = db.query(
                func.date(WalletTransaction.created_at).label("date"),
                func.sum(WalletTransaction.settle_amount).label("total_amount")
            ).filter(
                WalletTransaction.wallet.has(user_id=user.id),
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
            # Settled from TransactionSettled table
            results_settled = db.query(
                func.date(TransactionSettled.settled_date).label("date"),
                func.sum(TransactionSettled.amount).label("total_amount")
            ).filter(
                TransactionSettled.user_id == user.id,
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
                WalletTransaction.payout_wallet.has(user_id=user.id),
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


@router.post("/add/settledPayIn", response_model=TransactionResponse)
def create_transaction(
    payload: SettledTransactionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == payload.merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    return add_settled_transaction(
        db=db,
        user_id=user.id,
        settled_date=payload.settled_date,
        txn_id=payload.txn_id,
        amount=payload.amount,
    )


@router.delete("/delete/settledPayIn/{txn_id}")
def delete_transaction(
    merchant_id: str,
    txn_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")
    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    # Optional: Validate ownership
    return delete_settled_transaction(db, txn_id)

@router.get("/list/settledPayIn", response_model=list[TransactionResponse])
def list_user_transactions_selled(
    merchant_id: str,
    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")
    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    transactions = db.query(TransactionSettled).filter(TransactionSettled.user_id == user.id).all()
    return transactions





@router.post("/addBalance/payout", response_model=TransactionResponse)
def create_payout(
    payload: SettledTransactionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")

    user = db.query(User).filter(User.user_token == payload.merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    return add_payout_transaction(
        db=db,
        user_id=user.id,
        settled_date=payload.settled_date,
        txn_id=payload.txn_id,
        amount=payload.amount,
    )


@router.delete("/delete/payout/{txn_id}")
def delete_payout(
    merchant_id: str,
    txn_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Permission denied")
    user = db.query(User).filter(User.user_token == merchant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not Found")

    # Optional: Validate ownership
    return delete_payout_transaction(db, txn_id)


