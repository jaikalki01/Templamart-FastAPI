
from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File, Query, Request
from fastapi.security import OAuth2PasswordRequestForm

from sqlalchemy import and_, func, cast, Date, or_, desc
from sqlalchemy.orm import Session

from app.crud.instamojo import get_product_id_by_amount_if_not_paid, add_customer_and_wallet_transaction, \
    get_instamojo_payment_details, get_instamojo_payment_info
from app.crud.sab_paisa import generate_payment_link_new_test
from app.models.models import *
from app.schemas.instamojo import PaymentResponse, PaymentRequest, PaymentInfoResponse, PaymentListResponse

from app.utils.auth_merchant import authenticate_user, create_access_token,get_current_user

from app.utils.database import get_db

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

"""@router.post("/login")
def login(form_data:  OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username,form_data.password, form_data.client_id, form_data.client_secret)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials or KYC not verified")

    token = create_access_token(data={"sub": user.api_merchants_credential.client_id})
    return {"access_token": token, "token_type": "bearer"}
"""

@router.post("/create-payment", response_model=PaymentResponse)
def create_payment_route(
    payload: PaymentRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    # Get user's wallet
    customer_id=str(uuid4())
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found for user")
    try:
        product_id,product_token = get_product_id_by_amount_if_not_paid(
            db=db,
            amount=payload.amount,
            customer_email=payload.email,
            customer_phone=payload.phone,
            buyer_name=payload.buyer_name,
            customer_id=customer_id  # Convert UUID to string if your function expects a string
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Continue payment creation using the `product_id`

    # Step 1: Create Payment
    payment_result = generate_payment_link_new_test(payload, product_token, customer_id)

    # Step 2: Add Customer & Wallet Transaction
    customer, wallet_txn = add_customer_and_wallet_transaction(
        db=db,
        result=payment_result,
        wallet_id=wallet.id,
        product_id=product_id
    )

    return payment_result


@router.get("/payment_requests/{order_id}", response_model=PaymentResponse)
def get_payment_request(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    return get_instamojo_payment_details(order_id)


@router.get("/payment_info/{txn_id}", response_model=PaymentInfoResponse)
def get_payment_status(
    txn_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    return get_instamojo_payment_info(txn_id)

@router.get("/payIn/payment_list", response_model=PaymentListResponse)
def get_payIn_payment_list(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(10, le=100)
):
    user_wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()

    if not user_wallet:
        raise HTTPException(status_code=404, detail="Wallet not found.")

    offset = (page - 1) * limit

    transactions = db.query(WalletTransaction).filter(
        WalletTransaction.wallet_id == user_wallet.id
    ).order_by(WalletTransaction.created_at.desc()).offset(offset).limit(limit).all()

    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found.")

    results = []
    for tx in transactions:
        results.append({
            "id": tx.order_id,
            "txn_id": tx.txn_id or "",
            "order_id": tx.order_id or "",
            "amount": tx.amount,
            "settle_amount":tx.settle_amount,
            "status": tx.status,
            "payIn_mode": tx.payIn_mode or "",
            "description": tx.description or "",
            "created_at": tx.created_at.isoformat(),
            "customer": {
                "customer_id": tx.customer.customer_id if tx.customer else "",
                "name": tx.customer.name if tx.customer else "",
                "email": tx.customer.email if tx.customer else "",
                "phone": tx.customer.phone if tx.customer else "",
            } if tx.customer else None
        })

    return {"transactions": results}

@router.get("/payOut/payment_list", response_model=PaymentListResponse)
def get_payOut_payment_list(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
):
    # 🔍 Get current user's wallet
    user_wallet = db.query(Wallet).filter(PayOutWallet.user_id == current_user.id).first()

    if not user_wallet:
        raise HTTPException(status_code=404, detail="Wallet not found for current user.")

    # Pagination logic
    offset = (page - 1) * limit

    # 🔍 Filter transactions by wallet_id with reverse chronological order
    transactions = db.query(WalletTransaction).filter(
        WalletTransaction.wallet_id == user_wallet.id
    ).order_by(desc(WalletTransaction.created_at)).offset(offset).limit(limit).all()

    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found.")

    return {"transactions": transactions}


from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import HTTPException

@router.get("/{product_token}/{order_id}", response_class=HTMLResponse)
def redirect_to_gateway(product_token: str, order_id: str, db: Session = Depends(get_db)):
    # Try WalletTransaction first
    transaction = db.query(WalletTransaction).filter(WalletTransaction.order_id == order_id).first()

    # Fallback to PurchaseUser if WalletTransaction not found
    if transaction:
        gateway_url = transaction.order_token
    else:
        purchase = db.query(PurchaseUser).filter(PurchaseUser.id == order_id).first()
        if not purchase or not purchase.payment_url:
            raise HTTPException(status_code=404, detail="Invalid or expired link")
        gateway_url = purchase.payment_url

    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta http-equiv="refresh" content="3;url={gateway_url}">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Redirecting | TemplaMart</title>
        <!-- Google Analytics -->
        <script async src="https://www.googletagmanager.com/gtag/js?id=G-SZ52PD17X3"></script>
        <script>
          window.dataLayer = window.dataLayer || [];
          function gtag(){{dataLayer.push(arguments);}}
          gtag('js', new Date());
          gtag('config', 'G-SZ52PD17X3');
        </script>
        <style>
            body {{
                margin: 0;
                padding: 0;
                display: flex;
                align-items: center;
                justify-content: center;
                height: 100vh;
                background: #f2f2f2;
                font-family: 'Segoe UI', sans-serif;
                text-align: center;
            }}
            .loader {{
                font-size: 1.5rem;
                color: #444;
            }}
        </style>
    </head>
    <body>
        <div class="loader">
            Redirecting to secure payment gateway...<br>
            Please wait.
        </div>
        <script>
            setTimeout(() => {{
                window.location.href = "{gateway_url}";
            }}, 3000);
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)
