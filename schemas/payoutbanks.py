# schemas/payout.py
from pydantic import BaseModel, Field, validator, ConfigDict
from typing import Optional
import re

class PayoutBankAccountCreate(BaseModel):
    account_holder_name: str = Field(..., min_length=3, max_length=100)
    account_number: str = Field(..., min_length=8, max_length=30)
    ifsc_code: str
    bank_name: Optional[str]
    bank_branch: Optional[str]
    account_type: Optional[str]
    bank_address: Optional[str]

    @validator('account_type')
    def validate_account_type(cls, v):
        if v and v.lower() not in {"savings", "current"}:
            raise ValueError("account_type must be 'savings' or 'current'")
        return v

    @validator('ifsc_code')
    def validate_ifsc_code(cls, v):
        pattern = r"^[A-Z]{4}0[A-Z0-9]{6}$"
        if not re.fullmatch(pattern, v.upper()):
            raise ValueError("Invalid IFSC code. It should be like 'HDFC0001234'")
        return v.upper()

class PayoutBankAccountUpdate(PayoutBankAccountCreate):
    pass

class PayoutBankAccountOut(BaseModel):
    id: int
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str | None = None
    bank_branch: str | None = None
    account_type: str | None = None
    bank_address: str | None = None
    is_validate: bool

    model_config = ConfigDict(from_attributes=True)
