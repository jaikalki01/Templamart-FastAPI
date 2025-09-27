from typing import Optional

from fastapi import FastAPI, HTTPException
import httpx
import time
import os


# ===== CONFIGURATION =====
UAT_AUTH_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token"
SDK_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/sdk/order"
COMMON_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/pay"

CLIENT_ID = os.getenv("CLIENT_ID", "JTPLUAT_2507211225580202")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "Y2QzZDNmOTctMDBmYS00OWZlLTlmYjMtZWVlOWIwY2NmY2Qx")
CLIENT_VERSION = "1"
MID = "JTPLUAT"

REDIRECT_URL = "https://www.example.com/payment-success"

# ===== ACCESS TOKEN =====
async def get_access_token():
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "client_version": CLIENT_VERSION,
        "grant_type": "client_credentials"
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(UAT_AUTH_URL, data=data, headers=headers)
        if response.status_code == 200:
            return response.json()["access_token"]
        else:
            raise HTTPException(status_code=500, detail=f"Access Token Error: {response.text}")

# ===== HEADERS =====
"""def build_headers(token: str, source: str, channel: str = "", app_id: str = "", ):
    base_headers = {
        "Content-Type": "application/json",
        "Authorization": f"O-Bearer {token}",
        "X-MERCHANT-ID": MID,
        "X-SOURCE": "API"
    }

    if source == "web":
        base_headers.update({
            "X-SOURCE-CHANNEL": "web",
            "X-BROWSER-FINGERPRINT": "8357426ac73fcd60b17355ab7de60421",
            "USER-AGENT": "Mozilla/5.0...",
            "X-MERCHANT-DOMAIN": "https://www.store.com",
            "X-MERCHANT-IP": "11.123.123.212",
            "X-SOURCE-REDIRECTION-TYPE": "MERCHANT_REDIRECTION"
        })
    elif source in ["android", "ios"]:
        base_headers.update({
            "X-SOURCE-CHANNEL": source,
            "X-SOURCE-CHANNEL-VERSION": channel,
            "X-MERCHANT-APP-ID": app_id,
            "X-MERCHANT-IP": "11.123.123.212"
        })

    return base_headers
"""
def build_headers(
    token: str,
    source: str,
    channel: Optional[str],
    app_id: Optional[str],
    domain: Optional[str],
    ip: str,
    redirection_type: Optional[str]
):
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"O-Bearer {token}",
        "X-MERCHANT-ID": MID,
        "X-SOURCE": "API"
    }

    if source == "web":
        headers.update({
            "X-SOURCE-CHANNEL": "web",
            "X-BROWSER-FINGERPRINT": "random-hash-123456",  # optional, random/fixed
            "USER-AGENT": "Mozilla/5.0...",
            "X-MERCHANT-DOMAIN": domain,
            "X-MERCHANT-IP": ip,
            "X-SOURCE-REDIRECTION-TYPE": redirection_type
        })
    elif source in ["android", "ios"]:
        headers.update({
            "X-SOURCE-CHANNEL": source,
            "X-SOURCE-CHANNEL-VERSION": channel,
            "X-MERCHANT-APP-ID": app_id,
            "X-MERCHANT-IP": ip
        })

    return headers

# ===== PAYMENT ROUTES =====
async def initiate_payment(source: str, channel: str = "", app_id: str = ""):
    token = await get_access_token()
    order_id = f"TX{int(time.time())}"

    headers = build_headers(token, source, channel, app_id)

    payload = {
        "merchantOrderId": order_id,
        "amount": 1000,
        "paymentFlow": {
            "type": "PG_CHECKOUT",
            "message": f"UAT Payment via {source}",
            "merchantUrls": {
                "redirectUrl": REDIRECT_URL
            }
        },
        "paymentModeConfig": {
            "enabledPaymentModes": [
                {
                    "type": "UPI_INTENT"
                },
                {
                    "type": "UPI_COLLECT"
                },
                {
                    "type": "UPI_QR"
                },
                {
                    "type": "NET_BANKING"
                },
                {
                    "type": "CARD",
                    "cardTypes": [
                        "DEBIT_CARD",
                        "CREDIT_CARD"
                    ]
                }
            ],
    }
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(SDK_URL, json=payload, headers=headers)
        if response.status_code == 200:
            return response.json()
        else:
            raise HTTPException(status_code=400, detail=f"Payment Failed: {response.text}")

# ===== ROUTES =====
