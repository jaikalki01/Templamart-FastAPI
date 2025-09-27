from pydantic import BaseModel, Field
from typing import Optional

class PaymentRequest(BaseModel):
    source: str = Field(..., example="web")  # web / android / ios / api
    amount: int = Field(..., example=1000)   # in paisa
    message: str = Field(..., example="Payment via merchant site")

    # Header-related fields
    channel: Optional[str] = Field(None, example="17.1.2")
    app_id: Optional[str] = Field(None, example="com.abc.pro.www")
    merchant_domain: Optional[str] = Field(None, example="https://merchant.com")
    merchant_ip: str = Field(..., example="11.123.123.212")
    redirection_type: Optional[str] = Field("MERCHANT_REDIRECTION", example="MERCHANT_REDIRECTION")

class PaymentResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None
