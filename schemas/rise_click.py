# Request model
from typing import Optional

from pydantic import BaseModel, Field


class PaymentRequest(BaseModel):
    operator: str = Field(..., description="Provided by your account team")
    unique_id: str = Field(..., description="Unique transaction ID")
    amount: float = Field(..., gt=10, description="Amount in INR, must be greater than ₹10")
    mobile: str = Field(..., description="User's real mobile number")
    webhook: str = Field(..., description="Webhook URL for success notification")

# Response model (optional but useful for docs)
class PaymentResponse(BaseModel):
    status: str
    code: str
    remark: str
    paymentLink: Optional[str] = None
    phonpeLink: Optional[str] = None
    paytmLink: Optional[str] = None
    gpayLink: Optional[str] = None