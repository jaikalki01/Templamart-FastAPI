from enum import Enum
from pydantic import BaseModel, EmailStr, constr, Field
from typing import Optional, Literal, List
from datetime import datetime, date


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    username:str
    phone_number:str
    joinDate: str
    status: Literal["active", "suspended", "inactive"]
    purchaseCount: int

class SellerOut(BaseModel):
    id: str
    name: str
    email: str
    joinDate: str
    status: str  # "approved" | "pending" | "rejected"
    templateCount: int
    salesCount: int
    revenue: float

    class Config:
        from_attributes = True


class TemplateOut(BaseModel):
    id: str
    name: str
    sellerName: str
    sellerId: str
    category: str
    price: float
    featured: bool
    status: Literal["active", "pending", "rejected"]
    uploadDate: str
    sales: int

class CategoryOut(BaseModel):
    id: str
    name: str
    slug: str
    description: str
    templateCount: int
    featured: bool

class CategoryCreate(BaseModel):
    name: str
    slug: str
    description: str = ""
    featured: bool = False

class CategoryUpdate(BaseModel):
    name: str
    slug: str
    description: str = ""
    featured: bool

class SaleResponse(BaseModel):
    id: str
    templateName: str
    templateId: str
    sellerName: str
    sellerId: str
    buyerName: str
    buyerId: str
    price: float
    commissionRate: float
    sellerPayout: float
    platformFee: float
    date: str
    status: Literal["completed", "refunded", "disputed"]


class PayoutResponse(BaseModel):
    id: int
    sellerId: int
    sellerName: str
    amount: float
    requestDate: datetime
    status: Literal["pending", "completed", "failed"]
    paymentMethod: str  # Add this from related user or separate table

    class Config:
        from_attributes = True
class PayoutRequestCreate(BaseModel):
    amount: float = Field(..., gt=0)

class PayoutActionRequest(BaseModel):
    payout_id: int
    action: Literal["approve", "reject"]



#api admin base

class BankAccount(BaseModel):
    bank_name: str
    approval: bool

class MerchantBase(BaseModel):
    username:str
    name: str
    email: str

class MerchantCreate(MerchantBase):
    pass

class MerchantUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    status: Optional[str] = None
    kycStatus: Optional[bool] = None

class Merchant(MerchantBase):
    id: str
    status: str
    kycStatus: str
    bankac: List[BankAccount]
    joinedDate: str
    wallet: float
    payoutwallet: float
    transactionVolume: float

    class Config:
        from_attributes = True


class BankAccountOut(BaseModel):
    id: int
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str
    bank_branch: str
    account_type: str  # e.g., "savings", "current"
    bank_address: str
    is_primary: bool
    approval: bool


class CompanyDocOut(BaseModel):
    # Original director fields

    approval: bool

    # CompanyDocument fields
    business_type: Optional[str]
    gst_no: Optional[str]
    moa: Optional[str]
    aoa: Optional[str]
    coi_certificate: Optional[str]
    gst_certificate: Optional[str]
    company_pan_img: Optional[str]
    coi_number: Optional[str]
    company_pan: Optional[str]

    rent_agreement_or_electricity: Optional[str]
    board_resolution: Optional[str]
    criminal_undertaking: Optional[str]
    cancel_cheque: Optional[str]
    bank_statement: Optional[str]
    bou_doc: Optional[str]

    company_name: Optional[str]
    website_url: Optional[str]
    ip_address: Optional[str]
    cin_no: Optional[str]
    company_email: Optional[str]
    company_contact_number: Optional[str]

    company_policy_url: Optional[str]
    terms_policy_url: Optional[str]
    refund_policy_url: Optional[str]
    privacy_policy_url: Optional[str]
    shipping_policy_url: Optional[str]

    #company_doc_approval: Optional[bool]  # Avoid name collision with director's approval


class CompanyDirectorOut(BaseModel):
    id: int
    director_name: str
    director_pan: str
    director_aadhaar: str
    member_type: str
    share: float
    approval: bool
    director_aadhaar_img: str
    director_pan_img: str


class ApiMerchantCredentialOut(BaseModel):
    client_id: str
    secret_key: str
    salt_key1: str
    salt_key2: str
    salt_key3: str


class TicketSizeOut(BaseModel):
    size: float  # ✅ accepts values like 100.0 or 200.0
    created_at: str


class ApiMerchantSetupOut(BaseModel):
    #user_id: int
    #provider_id: int
    payIn_upi_charges: float = 0.0
    payIn_credit_card_charges: float = 0.0
    payIn_debit_card_charges: float = 0.0
    payIn_wallet_charges: float = 0.0
    payIn_other_charges: float = 0.0
    payOut_neft_charges: float = 0.0
    payOut_upi_charges: float = 0.0
    payOut_imps_charges: float = 0.0
    payOut_rtgs_charges: float = 0.0
    payOut_other_charges: float = 0.0

class MerchantProfileOut(BaseModel):
    id: str
    name: str
    email: str
    status: str
    kycStatus: str
    joinedDate: str
    wallet: float
    payoutwallet: float
    transactionVolume: float
    bankAccounts: List[BankAccountOut]
    companyDocs: Optional[CompanyDocOut]
    directors: List[CompanyDirectorOut]
    apiMerchantCredential: Optional[ApiMerchantCredentialOut]
    #ApiMerchantSetup: list[ApiMerchantSetupOut]
    ticketSizes: List[TicketSizeOut]

# schemas/api_provider.py


class ApiProviderBase(BaseModel):
    provider_name: str
    payIn_upi_charges: float = 0.0
    payIn_credit_card_charges: float = 0.0
    debit_card_charges: float = 0.0
    payIn_wallet_charges: float = 0.0
    payIn_other_charges: float = 0.0
    payOut_neft_charges: float = 0.0
    payOut_upi_charges: float = 0.0
    payOut_imps_charges: float = 0.0
    payOut_rtgs_charges: float = 0.0
    payOut_other_charges: float = 0.0
    provider_client_id: Optional[str] = None
    provider_secret_key: Optional[str] = None
    salt_key: Optional[str] = None
    salt_key2: Optional[str] = None
    salt_key3: Optional[str] = None

class ApiProviderCreate(ApiProviderBase):
    pass

class ApiProviderUpdate(BaseModel):
    provider_name: Optional[str] = None
    payIn_upi_charges: Optional[float] = None
    payIn_credit_card_charges: Optional[float] = None
    debit_card_charges: Optional[float] = None
    payIn_wallet_charges: Optional[float] = None
    payIn_other_charges: Optional[float] = None
    payOut_neft_charges: Optional[float] = None
    payOut_upi_charges: Optional[float] = None
    payOut_imps_charges: Optional[float] = None
    payOut_rtgs_charges: Optional[float] = None
    payOut_other_charges: Optional[float] = None
    provider_client_id: Optional[str] = None
    provider_secret_key: Optional[str] = None
    salt_key: Optional[str] = None
    salt_key2: Optional[str] = None
    salt_key3: Optional[str] = None

class ApiProvider(ApiProviderBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# schemas/api_merchant_setup.py

class ApiMerchantBase(BaseModel):
    #user_id: int
    provider_id: int
    payIn_upi_charges: float = 0.0
    payIn_credit_card_charges: float = 0.0
    payIn_debit_card_charges: float = 0.0
    payIn_wallet_charges: float = 0.0
    payIn_other_charges: float = 0.0
    payOut_neft_charges: float = 0.0
    payOut_upi_charges: float = 0.0
    payOut_imps_charges: float = 0.0
    payOut_rtgs_charges: float = 0.0
    payOut_other_charges: float = 0.0

class ApiMerchantCreate(ApiMerchantBase):
    pass

class ApiMerchantUpdate(BaseModel):
    provider_id: Optional[int] = None
    payIn_upi_charges: Optional[float] = None
    payIn_credit_card_charges: Optional[float] = None
    payIn_debit_card_charges: Optional[float] = None
    payIn_wallet_charges: Optional[float] = None
    payIn_other_charges: Optional[float] = None
    payOut_neft_charges: Optional[float] = None
    payOut_upi_charges: Optional[float] = None
    payOut_imps_charges: Optional[float] = None
    payOut_rtgs_charges: Optional[float] = None
    payOut_other_charges: Optional[float] = None

class ApiMerchant(ApiMerchantBase):
    id: int
    provider_name: str
    created_at: datetime

    class Config:
        from_attributes = True



class WalletBase(BaseModel):
    balance: float = 0.0


class PayOutWalletBase(BaseModel):
    balance: float = 0.0


class ApiMerchantCredentialBase(BaseModel):
    client_id: Optional[str] = None
    secret_key: Optional[str] = None
    salt_key1: Optional[str] = None
    salt_key2: Optional[str] = None
    salt_key3: Optional[str] = None
    mid: str

class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str]
    phone_number: Optional[str]
    role:int=2


class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str]
    phone_number: Optional[str]
    kyc_verified: Optional[bool]

class ApprovalUpdateRequest(BaseModel):
    approval: bool
class StatusUpdateRequest(BaseModel):
    status: str  # should be 'active' or 'inactive'


class KycStatusUpdateRequest(BaseModel):
    kycStatus: str  # should be 'approved' or 'pending'


class TransactionTypeEnum(str, Enum):
    PayIn = "PayIn"
    PayOut = "PayOut"
    Settled = "Settled"

class TransactionStatus(str, Enum):
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"
class TransactionBase(BaseModel):
    transaction_type: TransactionTypeEnum
    order_id: Optional[str] = None
    order_token: Optional[str] = None
    payIn_mode: Optional[str] = None
    status: TransactionStatus = TransactionStatus.PENDING
    customer_id: Optional[int] = None
    amount: float
    settle_amount: Optional[float] = 0.0
    balance_amount:Optional[float] = 0.0
    gst: Optional[float] = 0.0
    reference_id: Optional[str] = None
    txn_id: Optional[str] = None
    description: Optional[str] = None

class Transaction(TransactionBase):
    id: int
    created_at: datetime
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None

    class Config:
        from_attributes = True


class PaginatedTransactions(BaseModel):
    success: bool
    data: List[Transaction]
    count: int
    total: int
    page: int
    limit: int
class UserSummary(BaseModel):
    id: int
    full_name: str

    class Config:
        from_attributes = True

class TransactionResponse(BaseModel):
    id: int
    txn_id: str
    amount: float
    status: str
    txn_type: str
    settled_date: Optional[datetime]
    created_date: datetime


    class Config:
        from_attributes = True

class SettledTransactionRequest(BaseModel):
    merchant_id: str
    txn_id: str
    amount: float
    settled_date: datetime