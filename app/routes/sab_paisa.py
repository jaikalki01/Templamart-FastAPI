import json
import uuid

from fastapi import FastAPI, HTTPException, APIRouter, Body
from pydantic import BaseModel
import requests

from app.crud.sab_paisa import DecryptionUtil, EncryptionUtil
from app.schemas.sab_paisa import PaymentLinkInput, LinkPayload

router = APIRouter()

API_KEY = "cbab7836c8ab42369fe17f3547fbdbd2" # as password
PRODUCTION_KEY = "cbab7836c8ab42369fe17f3547fbdbd2"
TEST_SABPAISA_URL = "https://stage-paymentlinks.sabpaisa.in/api/link/"
PRODUCTION_SABPAISA_URL = "https://sendpaylink.sabpaisa.in/api/link/"
TEST_HEADERS = {
    "Content-Type": "application/json",
    "api-key": API_KEY
}
PRODUCTION_HEADERS = {
    "Content-Type": "application/json",
    "api-key": API_KEY
}

@router.post("/generate-payment-link_new/test")
def generate_payment_link_new_test(payload: LinkPayload):
    try:
        # Encrypt the payload
        decrypt_util = DecryptionUtil()
        util = EncryptionUtil()
        str_data = json.dumps(payload.dict())
        encrypted_data = util.encrypt(str_data, 'templa.pem', 'subpaisa.txt')
        response = requests.post(
            TEST_SABPAISA_URL,
            headers=TEST_HEADERS,
            json={"link_data": encrypted_data},
            timeout=30
        )
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=response.text)
        response_json = response.json()
        encrypted_response = response_json.get("response_data")

        if not encrypted_response:
            raise HTTPException(status_code=500, detail=f"No response_data in SabPaisa response.{response_json}")
        decrypted_data = decrypt_util.decrypt(encrypted_response, 'templa.pem', 'subpaisa.txt')
        return {"success": True, "decrypted_response": decrypted_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.post("/generate-payment-link_new/production")
def generate_payment_link_new_production(payload: LinkPayload):
    try:
        # Encrypt the payload
        decrypt_util = DecryptionUtil()
        util = EncryptionUtil()
        str_data = json.dumps(payload.dict())
        encrypted_data = util.encrypt(str_data, 'templa.pem', 'subpaisa.txt')
        response = requests.post(
            TEST_SABPAISA_URL,
            headers=PRODUCTION_HEADERS,
            json={"link_data": encrypted_data},
            timeout=30
        )
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=response.text)
        response_json = response.json()
        encrypted_response = response_json.get("response_data")

        if not encrypted_response:
            raise HTTPException(status_code=500, detail=f"No response_data in SabPaisa response.{response_json}")
        decrypted_data = decrypt_util.decrypt(encrypted_response, 'templa.pem', 'subpaisa.txt')
        return {"success": True, "decrypted_response": decrypted_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

