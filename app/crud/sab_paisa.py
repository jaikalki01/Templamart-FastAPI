import json
from datetime import datetime, timedelta

from cryptography import x509
import base64
import re
import uuid
from Crypto.Cipher import AES, PKCS1_OAEP
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.x509 import load_pem_x509_certificate
from fastapi import HTTPException
import requests

from app.models.models import india_tz
from app.schemas.instamojo import PaymentRequest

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

class DecryptionUtil:
    GCM_TAG_LENGTH = 16
    TRANSFORMATION = 'AES/GCM/NoPadding'
    ALGO_AES = 'AES'
    ALGO_RSA = 'RSA'
    ENCODING = 'UTF-8'
    HEADER_ENC_ALGO = 'RSA/ECB/OAEPPADDING'
    SIGNATURE = 'SHA256withRSA'
    SEPARATOR = ":"

    def decrypt(self, enc_text, private_key_file, public_key_file):
        decoded_message = base64.b64decode(enc_text)
        split = decoded_message.decode().split(self.SEPARATOR)
        encrypted_header_key = split[0]
        encryption_request_body = split[1]
        digital_signature = split[2]

        decrypted_header = self.decrypt_header(encrypted_header_key, private_key_file)
        self.verify_sha256_rsa(encryption_request_body, digital_signature, public_key_file)

        aes_key = decrypted_header
        iv = aes_key[:16]
        return self.decrypt_request_body(base64.b64decode(encryption_request_body), aes_key, iv)

    def decrypt_request_body(self, cipher_text, key, iv):
        cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
        plaintext = cipher.decrypt(cipher_text[:-self.GCM_TAG_LENGTH])
        cipher.verify(cipher_text[-self.GCM_TAG_LENGTH:])
        return plaintext.decode()

    def decrypt_header(self, data, private_key_file):
        encrypted_data = base64.b64decode(data)
        with open(private_key_file, 'rb') as f:
            private_key = RSA.import_key(f.read())
        cipher = PKCS1_OAEP.new(private_key)
        return cipher.decrypt(encrypted_data)

    def verify_sha256_rsa(self, encryption_request_body, digital_signature, public_key_file):
        try:
            with open(public_key_file, 'rb') as f:
                cert = x509.load_pem_x509_certificate(f.read(), default_backend())
            public_key = cert.public_key()

            # Convert the cryptography key to a format compatible with pycryptodome
            public_key_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            rsa_key = RSA.import_key(public_key_pem)

            signer = pkcs1_15.new(rsa_key)
            digest = SHA256.new(encryption_request_body.encode(self.ENCODING))
            signer.verify(digest, base64.b64decode(digital_signature))
        except Exception as e:
            #print(f"Error in RSA signature verification: {e}")
            raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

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
            raise HTTPException(status_code=500, detail=f"Error: {str(e)}")




def generate_payment_link_new_test(payload: PaymentRequest,product_token: str,client_request_id:str):
    try:
        # Encrypt the payload
        valid_from = datetime.now(india_tz)
        valid_to = valid_from + timedelta(days=1)
        decrypt_util = DecryptionUtil()
        util = EncryptionUtil()
        data = {
            "client_request_id": client_request_id,
            "payer_name": payload.buyer_name,
            #"valid_from":"",  # Format: YYYY-MM-DD HH:MM:SS
            #"valid_to": "",
            "valid_from": "2025-01-12 12:25:00",
            "valid_to": "2025-10-13 14:56:00",
            #"valid_from": valid_from.strftime("%Y-%m-%d %H:%M:%S"),
            #"valid_to": valid_to.strftime("%Y-%m-%d %H:%M:%S"),
            "payer_account_number": "8945903845334",
            "total_amount": float(payload.amount),
            "purpose": f"templa-product-{product_token}",
            "is_link_date_validity": False,
            "is_partial_payment_accepted": False
        }
        str_data = json.dumps(data)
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
        response_data= {"success": True, "decrypted_response": decrypted_data}
        #return {"success": True, "decrypted_response": decrypted_data}
        #decrypted_data = decrypt_util.decrypt(encrypted_response, 'templa.pem', 'subpaisa.txt')
        try:
            decrypted_data = json.loads(decrypted_data)
        except json.JSONDecodeError:
            return {"success": False, "message": "Decrypted response is not valid JSON"}

        return {
            #"success": True,
            #"order_id": decrypted_data.get("link_id"),
            #"gateway_url": decrypted_data.get("payment_link"),
            #"status": decrypted_data.get("status"),
            #"amount": payload.amount,  # replace with actual amount if needed
            #"message": decrypted_data.get("message")
            "id":decrypted_data.get("link_id"),
            "buyer_name":payload.buyer_name,
            "phone":payload.phone,
            "order_id": decrypted_data.get("link_id"),
            "gateway_url": decrypted_data.get("payment_link"),  # result["longurl"],
            "status": "pending",
            "amount": payload.amount,
            "email": payload.email,
            "product_id": payload.purpose
        }


        """return {
            "success": True,
            "order_id": response_data.get("link_id"),
            "gateway_url": response_data.get("payment_link"),
            "status": response_data.get("status"),
            "amount": payload.amount,  # replace with actual amount
            "message": response_data.get("message")
        }"""

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


