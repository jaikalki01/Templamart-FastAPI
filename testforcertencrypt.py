
import base64
import json
import re
import uuid

import requests
from Crypto.Cipher import AES, PKCS1_OAEP
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from Crypto.Random import random
from Crypto.Signature import pkcs1_15
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.x509 import load_pem_x509_certificate

API_URL = 'https://stage-paymentlinks.sabpaisa.in/api/link/'  # This is the LIVE endpoint. Use sandbox if needed.
API_KEY = 'cbab7836c8ab42369fe17f3547fbdbd2'  # Get this from SabPaisa
HEADERS = {
    "Content-Type": "application/json",
    "api-key": API_KEY
}
class EncryptionUtil:
    GCM_TAG_LENGTH = 16
    TRANSFORMATION = 'AES/GCM/NoPadding'
    ALGO_AES = 'AES'
    ALGO_RSA = 'RSA'
    ENCODING = 'UTF-8'
    HEADER_ENC_ALGO = 'RSA/ECB/OAEPPADDING'
    SIGNATURE = 'SHA256withRSA'
    SEPARATOR = ":"

    def encrypt(self, plain_text, private_key_file, public_key_file):
        # Generate a 32-byte dynamic key
        dynamic_key = str(uuid.uuid4()).replace('-', '')
        iv = self.get_iv_from_aes_key(dynamic_key).encode()
        dynamic_key = dynamic_key.encode()
        encrypted_request_body = self.encrypt_request_body_aes256(plain_text.encode(), dynamic_key, iv)
        encryption_request_body = base64.b64encode(encrypted_request_body).decode()
        digital_signature = self.sign_sha256_rsa(encryption_request_body, private_key_file)
        header_key = self.get_encrypt_header(dynamic_key, public_key_file)
        combined_data = base64.b64encode((
                                                 header_key + self.SEPARATOR + encryption_request_body + self.SEPARATOR + digital_signature).encode()).decode()
        # print(combined_data)
        return combined_data

    def get_iv_from_aes_key(self, encoded):
        return encoded[:16]

    def encrypt_request_body_aes256(self, plaintext, key, iv):
        cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
        ciphertext, tag = cipher.encrypt_and_digest(plaintext)
        return ciphertext + tag

    def sign_sha256_rsa(self, input_str, private_key_file):
        with open(private_key_file, 'rb') as f:
            private_key = RSA.import_key(f.read())
        signer = pkcs1_15.new(private_key)
        digest = SHA256.new(input_str.encode(self.ENCODING))
        signature = signer.sign(digest)
        return base64.b64encode(signature).decode()

    def get_encrypt_header(self, key_plain_text, public_key_file):
        try:
            key_byte_arr = key_plain_text
            public_key = self.get_public_key(public_key_file)

            # Convert the cryptography key to a format compatible with pycryptodome
            public_key_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            rsa_key = RSA.import_key(public_key_pem)

            cipher = PKCS1_OAEP.new(rsa_key)
            encrypted_byte = cipher.encrypt(key_byte_arr)
            return base64.b64encode(encrypted_byte).decode()
        except Exception as e:
            import traceback
            traceback.print_exc()
            return ""

    def get_public_key(self, public_key_file):
        try:
            with open(public_key_file, 'rb') as f:
                cert_content = f.read()

            # Extract only the certificate part
            cert_str = re.search(b'-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----', cert_content, re.DOTALL)
            if cert_str:
                cert_data = cert_str.group(0)
            else:
                raise ValueError("No valid certificate found in the file.")

            cert = load_pem_x509_certificate(cert_data, default_backend())
            return cert.public_key()
        except Exception as e:
            print(f"Error extracting public key: {e}")
            return None


if __name__ == '__main__':
    # Usage example
    util = EncryptionUtil()
    # for single link generation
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

    # for bulk link generation
    bulk_link_data = [
        {
            "client_request_id": random.randint(100000, 9999999),
            "payer_name": "annad",
            "valid_from": "2024-01-12 12:25:00",
            "valid_to": "2024-10-13 14:56:00",
            "payer_account_number": "8945903845334",
            "total_amount": 10,
            "purpose": "testing",
            "is_link_date_validity": False,
            "is_partial_payment_accepted": True
        },
        {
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
    ]
    enquiry_data = {
        "link_id": "f29bafba466d4d8881deebc2d4ad3b77",
        "transaction_id": ""
    }
    refund_data = {
        "client_trans_id": "20240802130350119587",
        "refund_reason": "testing encryption"
    }
    str_data = json.dumps(link_data)
    encrypted_data = util.encrypt(str_data, 'templa.pem', 'subpaisa.txt')
    print(encrypted_data)
    final_payload = {
        "link_data": encrypted_data
    }

    response = requests.post(API_URL, headers=HEADERS, json=final_payload)

    # === Handle Response ===
    print(f"Response Code: {response.status_code}")
    try:
        print("Response JSON:", response.json())
    except Exception as e:
        print("Error decoding response:", response.text)
