import json

from fastapi import FastAPI, HTTPException, APIRouter
from pydantic import BaseModel
import requests

from app.crud.sab_paisa import AESCipher, encrypt_data, decrypt_response_data
from app.schemas.sab_paisa import PaymentLinkInput, LinkPayload

router = APIRouter()

API_KEY = "cbab7836c8ab42369fe17f3547fbdbd2" # as password
SABPAISA_URL = "https://stage-paymentlinks.sabpaisa.in/api/link/"
#SABPAISA_URL = " https://sendpaylink.sabpaisa.in/api/link/"



@router.post("/generate-payment-link_new/")
def generate_payment_link_new(payload: LinkPayload):
    try:
        # Encrypt the payload
        encrypted = encrypt_data(payload.dict())

        # Call SabPaisa API
        response = requests.post(
            "https://stage-paymentlinks.sabpaisa.in/api/link/",
            headers={
                "api-key": f"{API_KEY}",
                "Content-Type": "application/json"
            },
            json={"link_data": encrypted},
            timeout=30
        )

        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=response.text)

        response_json = response.json()
        encrypted_response = response_json.get("response_data")

        if not encrypted_response:
            raise HTTPException(status_code=500, detail="No response_data in SabPaisa response.")

        # Decrypt and return
        decrypted_data = decrypt_response_data(encrypted_response)
        return {"success": True, "decrypted_response": decrypted_data}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")