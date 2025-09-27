from datetime import datetime
from typing import Optional, List, Any, Union, Dict

from pydantic import BaseModel, EmailStr, Field, constr, conint
from pydantic import BaseModel, Field, field_validator, constr, ValidationError
import re
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)

class LoginResponse(BaseModel):
    token: str



class PayoutRequest(BaseModel):
    amount: int = Field(..., gt=0)
    account_number: str = Field(..., min_length=8, max_length=20)
    bank: str
    ifsc: str = Field(..., min_length=11, max_length=11)
    mode: str
    order_id: str = Field(..., max_length=16)

    @field_validator('account_number')
    def account_number_must_be_numeric(cls, v):
        if not re.fullmatch(r"^[0-9]+$", v):
            raise ValueError("Account number must contain only digits")
        return v

    @field_validator('mode')
    def mode_must_be_valid(cls, v):
        if v not in ("IMPS", "NEFT"):
            raise ValueError("Mode must be 'IMPS' or 'NEFT'")
        return v

class PayoutResponse(BaseModel):
    status_code: Optional[int] = None
    message: Optional[str] = None
    data: Optional[Dict[str, Any]] = None  # ✅ Precise for your use case

class StatusCheckResponse(BaseModel):
    status_code: int
    message: str
    order_id: str
    data: Union[List[Any], Dict[str, Any]]

class TransactionItem(BaseModel):
    order_id: str
    amount: float
    status: str
    created_at: str  # Ensure .isoformat() is applied before sending
    description: Optional[str] = Field(None, description="Optional description of the transaction")
    settle_amount: float = Field(..., description="Service charge amount (float)")
    gst: float = Field(..., description="GST applied on service charge (float)")
    txn_id: Optional[str] = Field(None, description="Transaction ID or UTR (can be None)")


class Config:
        from_attributes=True

class TransactionResponseList(BaseModel):
    total: int
    transactions: List[TransactionItem]