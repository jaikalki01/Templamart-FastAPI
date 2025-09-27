from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# ✅ User Base Schema
class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    phone_number: Optional[str] = None


# ✅ Create User Schema
class UserCreate(UserBase):
    password: str


# ✅ Response Schema for User
class UserResponse(UserBase):
    id: int
    role: str
    kyc_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True
class SuccessResponse(BaseModel):
    success: bool


class UserProfile(BaseModel):

    full_name: str
    email: EmailStr
    created_at: str


class UserProfileUpdate(BaseModel):
    full_name: str
    email: EmailStr

class PurchaseHistoryItem(BaseModel):
    id: str  # This can be "ord-<id>"
    date: str  # Format like "2023-06-15"
    template: str  # Product name
    price: float
    templateId: str  # Product id
    download_link:str

class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

class EmailPreferences(BaseModel):
    marketing_emails: bool
    update_emails: bool

class CartItemCreate(BaseModel):
    product_id: str
    quantity: int

class CartItemUpdate(BaseModel):
    quantity: int

class PaymentItem(BaseModel):
    product_id: str
    price: float
    quantity: int
    total_price: float

class CreatePaymentRequest(BaseModel):
    items: List[PaymentItem]