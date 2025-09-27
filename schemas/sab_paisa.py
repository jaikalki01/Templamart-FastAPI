from pydantic import BaseModel


class LinkDetails(BaseModel):
    client_request_id: str
    payer_name: str
    valid_from: str
    valid_to: str
    payer_account_number: str
    total_amount: float
    purpose: str
    is_link_date_validity: bool = True
    is_partial_payment_accepted: bool = True

class PaymentLinkInput(BaseModel):
    client_request_id: str
    payer_name: str
    valid_from: str  # Format: YYYY-MM-DD HH:MM:SS
    valid_to: str
    payer_account_number: str
    total_amount: float
    purpose: str
    is_link_date_validity: bool = True
    is_partial_payment_accepted: bool = True


class LinkPayload(BaseModel):
    client_request_id: str
    payer_name: str
    valid_from: str
    valid_to: str
    payer_account_number: str
    total_amount: float
    purpose: str
    is_link_date_validity: bool
    is_partial_payment_accepted: bool

