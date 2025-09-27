from sqlalchemy.orm import Session
from starlette.responses import JSONResponse, FileResponse, StreamingResponse

#from app.models.models import Customer
from app.models.models import *
from app.schemas.instamojo import *
#from app.main import redirect_to_gateway

from fastapi import HTTPException, Depends

from datetime import datetime, timedelta
import requests
import os
from typing import Tuple
from app.utils.database import get_db

token_cache = {
    "access_token": None,
    "expires_at": None
}

# Constants (or load from environment/config)
CLIENT_ID = os.getenv("INSTAMOJO_CLIENT_ID", "ZTqlkTzIzWwDY7HJXflduq99tK6aLmYC7e0hSZp9")
CLIENT_SECRET = os.getenv("INSTAMOJO_CLIENT_SECRET", "Yica5eGjJRh8mwuh0xTxW7m9KOnvU7j0JgcQSHcMAA0n0xExlqkfI1Q1HdfqlzxEFZNY7Q2QeRxOyeJ0oMYkqKDjjORJnYnXJZTscBdGBRYzT8FeljlPY1CwHgJzY3BW")
TOKEN_URL = "https://api.instamojo.com/oauth2/token/"

def get_product_id_by_amount_if_not_paid(
    db: Session,
    amount: float,
    customer_email: str,
    customer_phone: str,  # ❌ not constr(...) here
    buyer_name: str,
    customer_id: str
) -> int:
    """
    Returns a random product ID matching the amount if the customer hasn't already made a successful payment for it.
    """
    # 🔍 Get customer by email
    customer = db.query(Customer).filter(Customer.email == customer_email).first()
    if not customer:
        customer = Customer(
            name=buyer_name,
            email=customer_email,
            phone=customer_phone,
            customer_id=customer_id
        )
        db.add(customer)
        db.commit()
        #raise ValueError("Customer not found")
    matching_products = db.query(Product).filter(Product.product_price == amount).all()
    if not matching_products:
        raise ValueError("No product found with the given amount.")

    # 🚫 Filter out already paid product_ids for the customer
    paid_product_ids = db.query(WalletTransaction.product_id).filter(
        WalletTransaction.customer_id == customer.id,
        WalletTransaction.status == "success",
        WalletTransaction.product_id.in_([p.id for p in matching_products])
    ).distinct().all()

    # Flatten to list
    paid_ids = [pid[0] for pid in paid_product_ids]

    # 🎲 Choose random unpaid product
    unpaid_products = [p for p in matching_products if p.id not in paid_ids]

    if not unpaid_products:
        raise ValueError("All matching products have already been paid for by this customer.")

    selected_product = random.choice(unpaid_products)
    return selected_product.id, selected_product.product_token


def add_customer_and_wallet_transaction(
    db: Session,
    result: dict,
    wallet_id: int,
    product_id: int
) -> Tuple[Customer, WalletTransaction]:
    required_keys = ["email", "buyer_name", "phone", "id", "order_id", "amount", "product_id"]
    missing = [key for key in required_keys if key not in result]
    if missing:
        raise ValueError(f"Missing keys in result: {missing}")

    customer = db.query(Customer).filter(Customer.email == result["email"]).first()

    # Create customer if not exist
    if not customer:
        customer = Customer(
            name=result["buyer_name"],
            email=result["email"],
            phone=result["phone"],
            customer_id=result["id"]
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)

    # Create wallet transaction
    wallet_txn = WalletTransaction(
        wallet_id=wallet_id,
        #payout_wallet_id=None,
        transaction_type=TransactionTypeEnum.PayIn,
        credit_debit="credit",
        order_id=result["order_id"],
        order_token=f"https://www.instamojo.com/@jaikalkitechnology/{result["order_id"]}",
        payIn_mode="InstaMojo",
        #status="pending",
        customer_id=customer.id,
        product_id=product_id,
        amount=float(result["amount"]),
        settle_amount=0.0,
        balance_amount=0.0,
        gst=0.0,
        reference_id=None,
        txn_id=None,
        description=result["product_id"],
        created_at=datetime.now(india_tz)
    )
    db.add(wallet_txn)
    db.commit()
    db.refresh(wallet_txn)

    return customer, wallet_txn

def create_instamojo_payment(payload: PaymentRequest, product_token: str) -> dict:
    url = "https://api.instamojo.com/v2/payment_requests/"
    access_token = get_instamojo_token()
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    data = {
        "purpose": f"templa-product-{product_token}",
        "amount": str(payload.amount),
        "buyer_name": payload.buyer_name,
        "email": payload.email,
        "phone": payload.phone,
        "webhook": "https://www.templamart.com/api/webhook",
        "allow_repeated_payments": str(payload.allow_repeated_payments)
    }

    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()
        result = response.json()

        # 🧾 Return only required fields
        return {
            "order_id": result["id"],
            "gateway_url":f"https://templamart.com/api/Gateway/{product_token}/{result["id"]}", #result["longurl"],
            "status": result["status"],
            "amount":result["amount"],
            "email": result["email"],
            "product_id":result['purpose']
        }

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Instamojo payment creation failed: {str(e)}")

def create_instamojo_payment_for_user(
    amount: float,
    buyer_name: str,
    email: str,
    phone: str,
    allow_repeated_payments: bool,
    product_token: str
) -> dict:
    url = "https://api.instamojo.com/v2/payment_requests/"
    access_token = get_instamojo_token()
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    data = {
        "purpose": f"templa-product-{product_token}",
        "amount": str(amount),
        "buyer_name": buyer_name,
        "email": email,
        "phone": phone,
        "webhook": "https://www.templamart.com/api/webhook",
        "allow_repeated_payments": allow_repeated_payments
    }

    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()
        result = response.json()

        return {
            "order_id": result["id"],
            "gateway_url": f"https://templamart.com/api/Gateway/{product_token}/{result['id']}",
            "status": result["status"],
            "amount": result["amount"],
            "email": result["email"],
            "product_id": result["purpose"]
        }


    except requests.RequestException as e:

        if e.response:
            print("❌ [Instamojo Error] Response JSON:", e.response.json())  # <- Add this

            print("❌ [Instamojo Error] Raw text:", e.response.text)  # <- And this

        raise HTTPException(

            status_code=500,

            detail=f"Instamojo payment creation failed: {e.response.text if e.response else str(e)}"

        )

def get_instamojo_token():
    # Check if token is still valid
    if token_cache["access_token"] and token_cache["expires_at"]:
        if datetime.utcnow() < token_cache["expires_at"]:
            return token_cache["access_token"]

    # Token expired or not present, regenerate
    payload = {
        'grant_type': 'client_credentials',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    }

    try:
        response = requests.post(TOKEN_URL, data=payload)
        response.raise_for_status()
        data = response.json()

        # Cache new token and expiry
        token_cache["access_token"] = data["access_token"]
        token_cache["expires_at"] = datetime.utcnow() + timedelta(seconds=data["expires_in"])

        return data["access_token"]

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Token generation failed: {str(e)}")

#@router.get("/login/token", response_model=TokenResponse)
def instamojo_login():
    access_token = get_instamojo_token()
    expires_in = int((token_cache["expires_at"] - datetime.utcnow()).total_seconds())
    return {
        "access_token": access_token,
        "expires_in": expires_in,
        "token_type": "Bearer"
    }



#@router.get("/instamojo/payment-details/{payment_id}", response_model=PaymentRequestDetails)
def get_instamojo_payment_details(order_id: str):
    access_token = get_instamojo_token()

    url = f"https://api.instamojo.com/v2/payment_requests/{order_id}/"

    headers = {
        'Authorization': f'Bearer {access_token}'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        result = response.json()
        return {
            "order_id": result["id"],
            "gateway_url": result["longurl"],
            "status": result["status"],
            "amount": result["amount"],
            "email":result["email"]
        }

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch payment details: {str(e)}")

#@router.get("/instamojo/payment-info/{payment_id}", response_model=InstamojoPaymentInfo)
def get_instamojo_payment_info(txn_id: str):
    access_token = get_instamojo_token()
    url = f"https://api.instamojo.com/v2/payments/{txn_id}/"

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        result = response.json()

        return {
            "txn_id": result["id"],

            "status": result["status"],
            "amount": result["amount"],
            "instrument_type":result["instrument_type"],
            "bank_reference_number":result["bank_reference_number"],
            "updated_at":result["updated_at"],
            "completed_at":result["completed_at"],
            'name': result['name'],
            'email': result['email'],
            'phone':result['phone']
        }

    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching payment info: {str(e)}")


#@router.get("/instamojo/payments", response_model=InstamojoPaymentList)
def get_all_instamojo_payments():
    access_token = get_instamojo_token()
    url = "https://api.instamojo.com/v2/payments/"
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()

        payments = [
            {
                "id": item["id"],
                "status": item["status"],
                "currency": item["currency"],
                "amount": item["amount"],
                "buyer_name": item.get("buyer_name"),
                "email": item.get("email"),
                "phone": item.get("phone"),
                "purpose": item["purpose"],
                "created_at": item["created_at"],
            }
            for item in data.get("payments", [])
        ]

        return {"payments": payments}

    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching payments: {str(e)}")

#@router.post("/instamojo/initiate-payment-request")
def initiate_payment_request():
    url = "https://api.instamojo.com/v2/gateway/orders/payment-request/"
    access_token = get_instamojo_token()

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.post(url, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

#@router.post("/instamojo/refund/{payment_id}")
def refund_payment(payment_id: str, refund_data: RefundRequest):
    url = f"https://api.instamojo.com/v2/payments/{payment_id}/refund/"
    access_token = get_instamojo_token()

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    payload = refund_data.dict()

    try:
        response = requests.post(url, headers=headers, data=payload)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

#@router.get("/instamojo/resolution-center/case/{case_id}")
def get_case_details(case_id: str):
    url = f"https://api.instamojo.com/v2/resolutioncenter/cases/{case_id}/"

    access_token = get_instamojo_token()

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

#@router.get("/test/payments")
def get_all_instamojo_test_payments():
    access_token = get_instamojo_token()
    url = "https://api.instamojo.com/v2/payments/"
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching payments: {str(e)}")

#@router.post("/test/create-payment")
def create_payment_test(payload: PaymentRequest):
    url = "https://api.instamojo.com/v2/payment_requests/"
    access_token = get_instamojo_token()
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    data = {
        "purpose": payload.purpose,
        "amount": str(payload.amount),
        "buyer_name": payload.buyer_name,
        "email": payload.email,
        "phone": payload.phone,
         "webhook":"https://www.templamart.com/api/webhook",
        "allow_repeated_payments": str(payload.allow_repeated_payments)
    }

    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()  # Raises HTTPError for 4xx or 5xx

        return response.json()

    except requests.exceptions.HTTPError as http_err:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"HTTP error occurred: {response.text}"
        )
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Error: {str(err)}")


#@router.get("/instamojo/payment/{payment_id}")
def get_instamojo_payment(payment_id: str):
    url = f"https://api.instamojo.com/v2/payments/{payment_id}/"

    access_token = get_instamojo_token()
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()  # Raise HTTPError for bad responses (4xx or 5xx)

        data = response.json()
        return JSONResponse(content=data, status_code=response.status_code)

    except requests.exceptions.HTTPError as e:
        return JSONResponse(
            content={"error": "Failed to retrieve payment", "details": response.text},
            status_code=response.status_code
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")