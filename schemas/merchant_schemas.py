from enum import Enum

from pydantic import BaseModel, EmailStr, constr, Field, validator, field_serializer
from typing import Optional, Literal, List
from datetime import datetime, date

class MerchantProfileResponse(BaseModel):
    name: str
    email: str
    phone: str

class PasswordChangeRequest(BaseModel):
    currentPassword: str
    newPassword: str

class CompanyDocumentSchema(BaseModel):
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

class CompanyDirectorSchema(BaseModel):
    director_name: str
    director_aadhaar: str
    director_pan: str
    director_aadhaar_img: str
    director_pan_img: str
    director_share: float
class KYCResponse(BaseModel):
    business_type:Optional[str]
    company_name: Optional[str]
    gst_no: Optional[str]
    company_pan: Optional[str]
    cin_no: Optional[str]
    moa: Optional[str]
    aoa: Optional[str]
    coi_certificate: Optional[str]
    gst_certificate: Optional[str]
    company_pan_img: Optional[str]
    rent_agreement_or_electricity: Optional[str]
    board_resolution: Optional[str]
    criminal_undertaking: Optional[str]
    cancel_cheque: Optional[str]
    bank_statement: Optional[str]
    bou_doc: Optional[str]
    website_url: Optional[str]
    ip_address: Optional[str]
    company_email: Optional[str]
    company_contact_number: Optional[str]
    company_policy_url: Optional[str]
    terms_policy_url: Optional[str]
    refund_policy_url: Optional[str]
    privacy_policy_url: Optional[str]
    shipping_policy_url: Optional[str]
    approval: bool

class CompanyDirectorResponse(BaseModel):
    id: int
    member_type: str
    director_name: str
    director_aadhaar: str
    director_pan: str
    director_aadhaar_img: str
    director_pan_img: str
    director_share: float
    approval: bool

    class Config:
        from_attributes = True

# Pydantic Models
class BankAccountBase(BaseModel):
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str = None
    bank_branch: str = None
    account_type: str = None
    bank_address: str = None
    is_primary: bool = False

    @validator('account_number')
    def validate_account_number(cls, v):
        if not v.isdigit():
            raise ValueError('Account number must contain only digits')
        return v


class BankAccountCreate(BankAccountBase):
    pass


class BankAccount(BankAccountBase):
    id: int
    user_id: int
    approval: bool

    class Config:
        from_attributes = True


class TicketSizesRequest(BaseModel):
    sizes: List[int]
class TicketSizeBase(BaseModel):
    size: float

    @validator('size')
    def validate_size(cls, v):
        if v < 100 or v > 49000:
            raise ValueError('Ticket size must be between 100 and 49,000')
        return v

class TicketSizeCreate(TicketSizeBase):
    pass

class TicketSizeRes(TicketSizeBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class PaginatedTicketSizeResponse(BaseModel):
    success: bool
    data: Optional[List[TicketSizeRes]] = None
    count: int
    total: int
    page: int
    limit: int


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


class TransactionCreate(TransactionBase):
    pass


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

class ApiMerchantCredentialSchema(BaseModel):

    client_id: str
    secret_key: str
    salt_key1: str
    salt_key2: str
    salt_key3: str
    mid: str
    webhook: Optional[str]

    class Config:
        from_attributes = True

class WebIp(BaseModel):

    website_url: Optional[str]
    ip_address: Optional[str]

    class Config:
        from_attributes = True

class UpdateWebhookSchema(BaseModel):
    webhook: Optional[str]

class ApiProviderBase(BaseModel):
    provider_name: str | None = None  # We can fetch this from the joined `ApiProviderSetup` table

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


class ApiProvider(ApiProviderBase):
    id: int
    created_at: datetime

    @field_serializer('created_at')
    def format_created_at(self, value: datetime, _info):
        # Format date as "21st May 2025"
        day = value.day
        # Determine ordinal suffix
        if 11 <= day <= 13:
            suffix = 'th'
        else:
            suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')
        formatted_date = f"{day}{suffix} {value.strftime('%B %Y')}"
        return formatted_date

    class Config:
        from_attributes = True