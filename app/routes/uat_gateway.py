import time

import httpx
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.crud.tsp_phonepe import initiate_payment, get_access_token, MID, REDIRECT_URL, COMMON_URL, build_headers, \
    SDK_URL
from app.models.models import AllowedOrigin
from app.schemas.uat_phonepe import PaymentResponse, PaymentRequest
from app.utils.database import get_db
from app.utils.auth_merchant import authenticate_user, create_access_token,get_current_user


router = APIRouter()

def is_origin_allowed(db: Session, origin: str) -> bool:
    return db.query(AllowedOrigin).filter(AllowedOrigin.origin == origin).first() is not None


@router.post("/login")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):

    forwarded_for = request.headers.get("X-Forwarded-For")
    client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else request.client.host

    # Step 2: Get domain (from Host or custom header if needed)
    domain = request.headers.get("Host", "")

    # Step 3: Check against allowed origins (IP or domain)
    if not (is_origin_allowed(db, client_ip) or is_origin_allowed(db, domain)):
        raise HTTPException(status_code=403, detail="Access denied: IP or domain not allowed")

    user = authenticate_user(db, form_data.username, form_data.password, form_data.client_id, form_data.client_secret)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    access_token = create_access_token(data={"sub": user.username, "role": user.role})

    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/pay/order_create", response_model=PaymentResponse)
async def create_payment(request: PaymentRequest,
                         db: Session = Depends(get_db),
                         current_user: dict = Depends(get_current_user)
                         ):
    token = await get_access_token()
    order_id = f"TX{int(time.time())}"

    headers = build_headers(
        token=token,
        source=request.source,
        channel=request.channel,
        app_id=request.app_id,
        domain=request.merchant_domain,
        ip=request.merchant_ip,
        redirection_type=request.redirection_type
    )

    body = {
        "merchantOrderId": order_id,
        "amount": request.amount,
        "paymentFlow": {
            "type": "PG_CHECKOUT",
            "message": request.message,
            "merchantUrls": {
                "redirectUrl": REDIRECT_URL
            }
        },
        "paymentModeConfig": {
            "enabledPaymentModes": [
                {"type": "UPI_INTENT"},
                {"type": "UPI_COLLECT"},
                {"type": "UPI_QR"},
                {"type": "NET_BANKING"},
                {"type": "CARD", "cardTypes": ["DEBIT_CARD", "CREDIT_CARD"]}
            ]
        }
    }

    endpoint = SDK_URL if request.source in ["web", "android", "ios"] else COMMON_URL

    async with httpx.AsyncClient() as client:
        response = await client.post(endpoint, json=body, headers=headers)
        if response.status_code == 200:
            return PaymentResponse(success=True, data=response.json())
        else:
            return PaymentResponse(success=False, error=response.text)

