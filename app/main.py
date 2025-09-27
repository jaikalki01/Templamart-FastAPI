import asyncio
import random
from datetime import datetime
from typing import Dict

import requests
import uvicorn
from fastapi import FastAPI, Request, HTTPException, Depends, Form
from fastapi.staticfiles import StaticFiles

from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import JSONResponse, RedirectResponse, FileResponse

from starlette.templating import Jinja2Templates

from app.crud.mtm import background_status_checker
from app.models.models import WalletTransaction, india_tz, ApiMerchantSetup, ApiMerchantCredential, AllowedOrigin, \
    PurchaseUser
from app.routes.user_routes import router as user_router
from app.routes.seller_routes import router as seller_router
from app.routes.authenticate import router as auth_router
from app.routes.admin_routes import router as admin_router
from app.routes.product import router as product_router
from app.routes.merchant_routers import router as merchant_router
from app.routes.api_admin_routes import router as api_admin_router
from app.routes.instamojo import router as instaMojo_router
from app.routes.gateway import router as gateway_router
from app.routes.sab_paisa import router as sab_paisa_router
from app.routes.rise_click import router as rise_click_router
from app.routes.mtm import router as mtm_router
from app.routes.phone_pe import router as phonepe_router
from app.routes.uat_gateway import router as uat_mode
from app.routes.live_gateway import router as live
from contextlib import asynccontextmanager


from app.utils.database import init_db, get_db, SessionLocal


#from app.utils.hash_utils import get_allowed_origins
"""

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ✅ Run on startup
    init_db()
    yield
    # ✅ Run on shutdown (if needed)"""

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ✅ Startup logic
    init_db()
    #print("✅ DB Initialized")

    # ✅ Start background task
    task = asyncio.create_task(background_status_checker())
    #print("✅ Background task started")

    yield  # App runs here

    # ✅ Shutdown logic
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        #print("🔁 Background task cancelled gracefully")
        pass
# ✅ Initialize FastAPI with Lifespan
"""
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: launch background task
    task = asyncio.create_task(background_status_checker())

    yield  # 👈 app is running

    # Shutdown: cancel the task
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass"""

app = FastAPI(
    title="FAST API",
    description="API DOCS",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,  # Disable /docs
    redoc_url=None
)

"""# ✅ Include User Routes
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/assets", StaticFiles(directory="static/dist/assets"), name="assets")
app.mount("/merchant_static", StaticFiles(directory="static/merchant_static"), name="merchant_static")
"""
templates = Jinja2Templates(directory="templates")
import os
SECRET_KEY = os.urandom(24).hex()
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)


#allowed_origins = get_allowed_origins()
#allowed_origins = get_allowed_origins(db)
def get_allowed_origins_manual():
    db = SessionLocal()
    try:
        return [row.origin for row in db.query(AllowedOrigin).all()]
    finally:
        db.close()

allowed_origins = get_allowed_origins_manual()
#print(allowed_origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    #allow_origins=["http://localhost:8080", "https://dash.gurutvapay.com", "https://www.templamart.com"],  # Allow requests from React frontend
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods (GET, POST, PUT, DELETE, etc.)
    allow_headers=["*"],  # Allow all headers
)



app.include_router(auth_router, prefix="/api/v1/auth", tags=["Login"])
app.include_router(user_router, prefix="/api/v1/users", tags=["Users"])
app.include_router(seller_router, prefix="/api/v1/seller", tags=["Seller"])
app.include_router(admin_router, prefix="/api/v1/admin", tags=["Admin"])
app.include_router(product_router, prefix="/api/v1/product", tags=["Product"])
app.include_router(merchant_router, prefix="/api/v1/merchant", tags=["Merchants"])
app.include_router(api_admin_router, prefix="/api/v1/apiAdmin", tags=["ApiAdmin"])
app.include_router(instaMojo_router, prefix="/Gateway/InstaMojo", tags=["InstaMojo"])
app.include_router(gateway_router, prefix="/Gateway", tags=["Gateway"])
app.include_router(sab_paisa_router, prefix="/sab_paisa", tags=["SabPaisa"])
app.include_router(rise_click_router, prefix="/RiseClick", tags=["RiseClick"])
app.include_router(mtm_router, prefix="/api/v1/payOut", tags=["PayOut"])
app.include_router(phonepe_router, prefix="/api/v1/PhonePe", tags=["PhonePe"])
app.include_router(uat_mode,prefix="/uat_mode", tags=["UAT"])
app.include_router(live,prefix="/live", tags=["Live"])

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/templamart_assets", StaticFiles(directory="static/dist/assets"), name="templamart_assets")
app.mount("/merchant_assets", StaticFiles(directory="static/merchant_static/dist/assets"), name="merchant_assets")


@app.get("/")
async def serve_react(request: Request):
    host = request.headers.get("host", "")
    #print("[DEBUG] Host:", host)

    if "merchant.gurutvapay.com" in host:
        return FileResponse("static/merchant_static/dist/index.html")
    elif "templamart.com" in host:
        return FileResponse("static/dist/index.html")
    else:
        return {"error": "Unknown domain"}


@app.get("/{full_path:path}")
async def catch_all(full_path: str, request: Request):
    host = request.headers.get("host", "")

    match host:
        case h if "merchant.gurutvapay.com" in h:
            base_path = "static/merchant_static/dist"
        case h if "templamart.com" in h:
            base_path = "static/dist"
        case _:
            base_path = "static/dist"

    file_path = os.path.join(base_path, full_path)
    #print("[DEBUG] Host:", host, "| Looking for:", file_path)

    if os.path.isfile(file_path):
        return FileResponse(file_path)

    # Fallback to index.html
    return FileResponse(os.path.join(base_path, "index.html"))
"""@app.get("/")
async def serve_react(request: Request):
    host = request.headers.get("host", "")
    if "merchant.gurutvapay.com" in host:
        return FileResponse("static/merchant_static/dist/index.html")
    return FileResponse("static/dist/index.html")

@app.get("/{full_path:path}")
async def catch_all(full_path: str, request: Request):
    host = request.headers.get("host", "")
    base_path = "static/merchant_static/dist" if "merchant.gurutvapay.com" in host else "static/dist"
    file_path = os.path.join(base_path, full_path)

    if os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(file_path)

    # Fallback to React index.html for routing
    return FileResponse(os.path.join(base_path, "index.html"))"""
# ✅ Basic Root Check
"""@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("home/index.html", {"request": request})
"""
@app.post("/webhook")
async def instamojo_webhook(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    data = {key: value for key, value in form.items()}

    payment_request_id = data.get("payment_request_id")
    payment_id = data.get("payment_id")
    instamojo_status = data.get("status")

    if not payment_request_id:
        raise HTTPException(status_code=400, detail="Missing payment_request_id")

    # Step 1: Try WalletTransaction
    txn = db.query(WalletTransaction).filter(WalletTransaction.order_id == payment_request_id).first()

    if txn:
        if instamojo_status and instamojo_status.lower() == "credit":
            if txn.status == "pending":
                try:
                    process_successful_wallet_transaction(db, txn, payment_id)
                except:
                    pass  # silently ignore errors
            else:
                txn.txn_id = payment_id  # Just update txn_id if not pending
        else:
            txn.status = "failed"
            txn.txn_id = payment_id

        db.commit()
        db.refresh(txn)

        try:
            wallet = txn.wallet
            user = wallet.user
        except:
            wallet = None
            user = None

        # Optional webhook
        if user:
            try:
                webhook_row = db.query(ApiMerchantCredential.webhook).filter(
                    ApiMerchantCredential.user_id == user.id
                ).first()
                if webhook_row and webhook_row.webhook:
                    payload = {
                        "order_id": txn.order_id,
                        "status": txn.status,
                        "amount": txn.amount,
                        "settle_amount": txn.settle_amount,
                        "wallet_balance": wallet.balance if wallet else 0,
                        "txn_id": txn.txn_id,
                        "timestamp": str(txn.updated_at) if hasattr(txn, "updated_at") else str(datetime.now(india_tz))
                    }
                    send_transaction_webhook_sync(webhook_row.webhook, payload)
            except:
                pass

        return JSONResponse(content={
            "message": "Wallet transaction processed",
            "transaction_id": txn.id,
            "updated_status": txn.status,
            "txn_id": txn.txn_id
        })

    # Step 2: If not wallet txn, try PurchaseUser
    purchase = db.query(PurchaseUser).filter(PurchaseUser.id == payment_request_id).first()
    if not purchase:
        raise HTTPException(status_code=400, detail="Transaction not found")

    if instamojo_status and instamojo_status.lower() == "credit":
        purchase.status = "success"
        purchase.txn_id = payment_id
    else:
        purchase.status = "failed"
        purchase.txn_id = payment_id

    db.commit()
    db.refresh(purchase)

    return JSONResponse(content={
        "message": "Purchase transaction processed",
        "purchase_id": purchase.id,
        "updated_status": purchase.status,
        "txn_id": purchase.txn_id
    })

def process_successful_wallet_transaction(db: Session, txn: WalletTransaction, payment_id: str):
    txn.status = "success"
    txn.txn_id = payment_id

    try:
        wallet = txn.wallet
        user = wallet.user
        merchant_setup = db.query(ApiMerchantSetup).filter(ApiMerchantSetup.user_id == user.id).first()
        if not merchant_setup:
            return  # skip if setup not found

        upi_charge_percent = merchant_setup.payIn_upi_charges or 0.0
        charge_amount = (txn.amount * upi_charge_percent) / 100
        gst_amount = (charge_amount * 18) / 100
        settle_amount = txn.amount - charge_amount - gst_amount
        #gst_amount = (charge_amount * 18) / 100

        txn.settle_amount = round(settle_amount, 2)
        txn.balance_amount = round(charge_amount, 2)
        txn.gst = round(gst_amount, 2)

        wallet.balance += round(settle_amount, 2)
        wallet.last_updated = datetime.now(india_tz)
    except:
        pass  # skip errors silently


def send_transaction_webhook_sync(url: str, payload: Dict):
    try:
        requests.post(url, json=payload, timeout=10)
    except:
        pass  # skip all errors silently


"""@app.middleware("https")
async def route_by_domain(request: Request, call_next):
    host = request.headers.get("host", "")

    if "merchant.gurutvapay.com" in host:
        # Merchant domain
        path = request.url.path.strip("/")
        file_path = os.path.join("merchant_static", "dist", path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse("merchant_static/dist/index.html")

    else:
        # Default: templamart.com or www.templamart.com
        path = request.url.path.strip("/")
        file_path = os.path.join("static", "dist", path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse("static/dist/index.html")

@app.post("/rohit/webhook")
async def instamojo_webhook(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    data = {key: value for key, value in form.items()}
    return JSONResponse(content=data)"""
"""

@app.get("/")
async def serve_react(request: Request):
    return FileResponse("static/dist/index.html")

# Catch-all to support React Router
@app.get("/{full_path:path}")
async def catch_all(full_path: str):
    file_path = os.path.join("static", "dist", full_path)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return FileResponse("static/dist/index.html")
# Dummy function — replace with your DB logic

"""
if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True,  log_level="debug")
