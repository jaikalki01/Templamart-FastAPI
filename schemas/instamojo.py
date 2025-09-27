from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, EmailStr, constr, Field


class TokenResponse(BaseModel):
    access_token: str
    expires_in: int
    token_type: str
class PaymentRequest(BaseModel):
    purpose: Optional[str] = "Online Payment"  # ✅ Default fallback
    amount: float
    buyer_name: str
    email: str
    phone: constr(min_length=10, max_length=15)
    #webhook: Optional[str] = None
    allow_repeated_payments: bool = False

class PaymentResponse(BaseModel):
    order_id: str
    gateway_url: str
    status: str
    amount:float

class PaymentInfoResponse(BaseModel):
    txn_id: str
    status: bool
    amount: float
    instrument_type: str
    bank_reference_number: str
    updated_at: str
    completed_at: Optional[str]  # Optional in case it's not always present
    name: str
    email: str
    phone: str

class PaymentRequestDetails(BaseModel):
    id: str
    status: str
    buyer_name: Optional[str]
    email: Optional[EmailStr]
    phone: Optional[str]
    amount: float
    purpose: str
    shorturl: Optional[str]
    longurl: str
    payments_count: Optional[int]

class InstamojoPaymentInfo(BaseModel):
    id: str
    status: str
    currency: str
    amount: float
    buyer_name: Optional[str]
    email: Optional[EmailStr]
    phone: Optional[str]
    purpose: str
    fees: Optional[float]
    payments_request: Optional[str]
    created_at: str

class InstamojoPayment(BaseModel):
    id: str
    status: str
    currency: str
    amount: float
    buyer_name: Optional[str]
    email: Optional[EmailStr]
    phone: Optional[str]
    purpose: str
    created_at: str

class InstamojoPaymentList(BaseModel):
    payments: List[InstamojoPayment]

class RefundRequest(BaseModel):
    type: constr(min_length=1)
    body: constr(min_length=1)
    refund_amount: constr(min_length=1)
    transaction_id: constr(min_length=1)

class PaymentRequestPayload(BaseModel):
    amount: float = Field(..., gt=0)
    purpose: str
    buyer_name: str
    email: str
    phone: str
    redirect_url: str


class CustomerInfo(BaseModel):
    customer_id: str
    name: str
    email: str
    phone: str

    class Config:
        from_attributes = True

class TransactionInfo(BaseModel):
    id: str
    txn_id: Optional[str] = None
    order_id: Optional[str] = None
    amount: float
    settle_amount: Optional[float] = 0.0
    status: str
    payIn_mode: Optional[str] = None
    #description: Optional[str] = None
    created_at: datetime
    customer: Optional[CustomerInfo] = None

    class Config:
        from_attributes = True

class PaymentListResponse(BaseModel):
    transactions: List[TransactionInfo]