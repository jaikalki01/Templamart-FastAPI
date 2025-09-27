from typing import Dict

import httpx

PHONEPE_CLIENT_ID = "Mjk5OWNiN2MtNjA1OC00NjJhLTgxNzMtY2FlMDU5NzNkMDFk"
PHONEPE_CLIENT_SECRET = "CLIENT_SECRET"
TOKEN_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token"
PAY_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/pay"

async def get_phonepe_token() -> Dict:
    data = {
        "client_id": PHONEPE_CLIENT_ID,
        "client_secret": PHONEPE_CLIENT_SECRET,
        "client_version": "1",
        "grant_type": "client_credentials"
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    async with httpx.AsyncClient() as client:
        response = await client.post(TOKEN_URL, data=data, headers=headers)
        response.raise_for_status()
        return response.json()


async def create_phonepe_checkout(payload: dict, token: str) -> Dict:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"O-Bearer {token}"
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(PAY_URL, json=payload, headers=headers)
        response.raise_for_status()
        return response.json()

