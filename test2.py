import json
import random

import requests
from encryption_util import EncryptionUtil  # Assuming this is the class you created

# === Setup Paths ===
PRIVATE_KEY_PATH = 'templa.pem'         # Your private key (for signing)
PUBLIC_CERT_PATH = 'subpaisa.txt'     # SabPaisa's public key (for encrypting AES key)

# === Setup API Endpoint and Headers ===
API_URL = 'https://stage-paymentlinks.sabpaisa.in/api/link/'  # This is the LIVE endpoint. Use sandbox if needed.
API_KEY = 'cbab7836c8ab42369fe17f3547fbdbd2'  # Get this from SabPaisa
HEADERS = {
    "Content-Type": "application/json",
    "api-key": API_KEY
}

# === Create Link Data ===

link_data = {
    "client_request_id": random.randint(100000, 9999999),
    "payer_name": "annad",
    "valid_from": "2024-01-12 12:25:00",
    "valid_to": "2024-10-13 14:56:00",
    "payer_account_number": "8945903845334",
    "total_amount": 10,
    "purpose": "testing",
    "is_link_date_validity": False,
    "is_partial_payment_accepted": True
}
# === Encrypt Payload ===
util = EncryptionUtil()

#payload_str = json.dumps(link_data, sort_keys=True)
payload_str = json.dumps(link_data)
encrypted_link_data = util.encrypt(payload_str, PRIVATE_KEY_PATH, PUBLIC_CERT_PATH)
print(f"encrypt:{encrypted_link_data}")
# === Prepare Final Request ===
final_payload = {
    "link_data": encrypted_link_data
}
util = EncryptionUtil()
# for single link generation


# === Send Request ===
response = requests.post(API_URL, headers=HEADERS, json=final_payload)

# === Handle Response ===
print(f"Response Code: {response.status_code}")
try:
    print("Response JSON:", response.json())
except Exception as e:
    print("Error decoding response:", response.text)

