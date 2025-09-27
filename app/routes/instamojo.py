
from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File, Query
from sqlalchemy import and_, func, cast, Date, or_
from starlette import status
from starlette.requests import Request
from starlette.responses import JSONResponse, FileResponse, StreamingResponse
from app.models.models import *
from app.schemas.instamojo import *

from app.utils.authenticate import seller_required, get_current_user, login_required, api_seller_required
from app.utils.database import get_db
from app.utils.hash_utils import  verify_password, hash_password

router = APIRouter()


from fastapi import APIRouter, HTTPException

from datetime import datetime, timedelta
import requests
import os



# In-memory cache (you can also persist in DB or Redis)
token_cache = {
    "access_token": None,
    "expires_at": None
}

# Constants (or load from environment/config)
CLIENT_ID = os.getenv("INSTAMOJO_CLIENT_ID", "ZTqlkTzIzWwDY7HJXflduq99tK6aLmYC7e0hSZp9")
CLIENT_SECRET = os.getenv("INSTAMOJO_CLIENT_SECRET", "Yica5eGjJRh8mwuh0xTxW7m9KOnvU7j0JgcQSHcMAA0n0xExlqkfI1Q1HdfqlzxEFZNY7Q2QeRxOyeJ0oMYkqKDjjORJnYnXJZTscBdGBRYzT8FeljlPY1CwHgJzY3BW")
TOKEN_URL = "https://api.instamojo.com/oauth2/token/"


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

@router.get("/login/token", response_model=TokenResponse)
def instamojo_login():
    access_token = get_instamojo_token()
    expires_in = int((token_cache["expires_at"] - datetime.utcnow()).total_seconds())
    return {
        "access_token": access_token,
        "expires_in": expires_in,
        "token_type": "Bearer"
    }


@router.post("/create-payment", response_model=PaymentResponse)
def create_instamojo_payment(payload: PaymentRequest):
    access_token = get_instamojo_token()

    url = "https://api.instamojo.com/v2/payment_requests/"

    headers = {
        'Authorization': f'Bearer {access_token}'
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
        response.raise_for_status()
        result = response.json()
        return response.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Instamojo payment creation failed: {str(e)}")


@router.get("/instamojo/payment-details/{payment_id}", response_model=PaymentRequestDetails)
def get_instamojo_payment_details(payment_id: str):
    access_token = get_instamojo_token()

    url = f"https://api.instamojo.com/v2/payment_requests/{payment_id}/"

    headers = {
        'Authorization': f'Bearer {access_token}'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        result = response.json()
        return result
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch payment details: {str(e)}")


@router.get("/instamojo/payment-info/{payment_id}", response_model=InstamojoPaymentInfo)
def get_instamojo_payment_info(payment_id: str):
    access_token = get_instamojo_token()
    url = f"https://api.instamojo.com/v2/payments/{payment_id}/"

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        result = response.json()

        return result

    except requests.exceptions.HTTPError as e:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching payment info: {str(e)}")


@router.get("/instamojo/payments", response_model=InstamojoPaymentList)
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

@router.post("/instamojo/initiate-payment-request")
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

@router.post("/instamojo/refund/{payment_id}")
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

@router.get("/instamojo/resolution-center/case/{case_id}")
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

@router.get("/test/payments")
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

@router.post("/test/create-payment")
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


@router.get("/instamojo/payment/{payment_id}")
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