from pydantic import BaseModel, EmailStr, constr, Field
from typing import Optional, Literal
from datetime import datetime, date


# ✅ User Base Schema
class SellerBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    phone_number: Optional[str] = None


# ✅ Create User Schema
class SellerCreate(SellerBase):
    password: str


# ✅ Response Schema for User
class SellerResponse(SellerBase):
    id: int
    role: int
    kyc_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserSignup(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = None
    phone_number: Optional[str] = None

# ✅ KYC Schema
class KYCBase(BaseModel):
    document_type: constr(min_length=3, max_length=50)  # PAN, Aadhaar, GST
    document_number: constr(min_length=10, max_length=20)  # Format validation
# ✅ Company Schema
class CompanyBase(BaseModel):
    company_name: str
    company_address: Optional[str] = None
    no_of_employees: Optional[int] = 1

# ✅ Account Schema
class AccountBase(BaseModel):
    account_number: str
    bank_name: str
    ifsc_code: str
    account_holder_name: str


from pydantic import BaseModel, EmailStr, constr
from typing import List, Optional


class KYCDetailsSchema(BaseModel):
    document_type: constr(strip_whitespace=True, min_length=3, max_length=20)
    document_number: constr(strip_whitespace=True, min_length=5, max_length=20)


class SellerSignupSchema(BaseModel):
    username: constr(strip_whitespace=True, min_length=3)
    email: EmailStr
    password: constr(min_length=6)
    full_name: constr(strip_whitespace=True, min_length=3)
    phone_number: constr(strip_whitespace=True, min_length=10, max_length=15)
    company_name: constr(strip_whitespace=True, min_length=3)
    company_address: constr(strip_whitespace=True, min_length=5)
    no_of_employees: int
    account_number: constr(strip_whitespace=True, min_length=6)
    bank_name: constr(strip_whitespace=True, min_length=3)
    ifsc_code: constr(strip_whitespace=True, min_length=6, max_length=11)
    account_holder_name: constr(strip_whitespace=True, min_length=3)
    kyc_documents: List[KYCDetailsSchema]

class ProductOut(BaseModel):
    id: str
    title: str
    category: str
    price: float
    sales: int
    revenue: float
    status: str
    thumbnail: str
    created: str

class PurchaseCreate(BaseModel):
    user_id: int
    product_id: int
    amount_paid: float
    commission: float
    earning: float
    transaction_status: Literal["pending", "completed", "failed"]
    purchase_date: date


class WalletTransactionResponse(BaseModel):
    id: str
    date: str
    amount: float
    type: Literal["sale", "payout"]
    status: Literal["completed", "pending", "failed"]
    description: str

class WalletTransactionCreate(BaseModel):
    transaction_type: Literal['credit', 'debit']
    amount: float
    commission: float = 0.0
    earning: float = 0.0
    reference_id: str = None
    description: str = ""
    transaction_status: Literal["pending", "completed", "failed"] = "pending"

class PayoutRequestCreate(BaseModel):
    amount: float = Field(..., gt=0)

