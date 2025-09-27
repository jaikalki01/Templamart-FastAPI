import base64
import json
import os

from Crypto.Cipher import PKCS1_OAEP
from Crypto.Hash import SHA256
from Crypto.Signature import pkcs1_15
from Cryptodome.Cipher import AES
from base64 import b64encode, b64decode
from Crypto.PublicKey import RSA
import uuid
import base64
import json

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography import x509
class AESCipher(object):

    def __init__(self, key, iv):
        self.bs = 16
        self.key = bytes(key, "utf-8")
        self.iv = bytes(iv, 'utf-8')

    def encrypt(self, raw):
        raw = self._pad(raw)
        iv = self.iv

        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        return base64.b64encode(cipher.encrypt(raw.encode()))

    def decrypt(self, enc):
        enc = base64.b64decode(enc)
        iv = self.iv
        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        return self._unpad(cipher.decrypt(enc)).decode('utf-8')

    def _pad(self, s):
        return s + (self.bs - len(s) % self.bs) * chr(self.bs - len(s) % self.bs)

    @staticmethod
    def _unpad(s):
        return s[:-ord(s[len(s) - 1:])]



with open("domain_private_key.pem", "rb") as f:
    private_key = RSA.import_key(f.read())
with open("sabpaisa.crt", "rb") as f:
    sabpaisa_public_key = RSA.import_key(f.read())

def encrypt_data(data_dict):
    # Generate dynamic 32-byte AES key
    aes_key = os.urandom(32)
    iv = aes_key[:16]

    # AES GCM encryption
    json_data = json.dumps(data_dict).encode()
    cipher_aes = AES.new(aes_key, AES.MODE_GCM, nonce=iv)
    ciphertext, tag = cipher_aes.encrypt_and_digest(json_data)
    aes_encrypted_data = ciphertext + tag

    # Encrypt AES key with RSA
    cipher_rsa = PKCS1_OAEP.new(sabpaisa_public_key)
    encrypted_aes_key = cipher_rsa.encrypt(aes_key)

    # Sign the AES encrypted data with your private key
    h = SHA256.new(aes_encrypted_data)
    signature = pkcs1_15.new(private_key).sign(h)

    # Combine and base64 encode
    combined = encrypted_aes_key + b":" + aes_encrypted_data + b":" + signature
    return b64encode(combined).decode()

def decrypt_response_data(response_data_b64: str):
    decoded = b64decode(response_data_b64)
    rsa_key, aes_data, signature = decoded.split(b":", 2)

    # Decrypt AES key
    cipher_rsa = PKCS1_OAEP.new(private_key)
    aes_key = cipher_rsa.decrypt(rsa_key)
    iv = aes_key[:16]

    # Split tag from AES data
    tag = aes_data[-16:]
    ciphertext = aes_data[:-16]

    # Verify signature
    h = SHA256.new(aes_data)
    pkcs1_15.new(sabpaisa_public_key).verify(h, signature)

    # Decrypt
    cipher_aes = AES.new(aes_key, AES.MODE_GCM, nonce=iv)
    decrypted = cipher_aes.decrypt_and_verify(ciphertext, tag)
    return json.loads(decrypted.decode())




# Paths
YOUR_PRIVKEY_PATH = "domain_private_key.pem"
PROVIDER_CERT_PATH = "sabpaisa.crt"

# API Details
PROVIDER_API_URL = "https://stage-paymentlinks.sabpaisa.in/api/link/"
API_KEY = "cbab7836c8ab42369fe17f3547fbdbd2"


def load_private_key(path):
    with open(path, "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def load_public_key_from_cert(path):
    with open(path, "rb") as f:
        cert = x509.load_pem_x509_certificate(f.read())
        return cert.public_key()


def encrypt_payload(data: dict):
    plaintext = json.dumps(data).encode()
    aes_key = uuid.uuid4().bytes + uuid.uuid4().bytes  # 32 bytes key
    iv = aes_key[:16]

    aesgcm = AESGCM(aes_key)
    ciphertext = aesgcm.encrypt(iv, plaintext, None)

    private_key = load_private_key(YOUR_PRIVKEY_PATH)
    signature = private_key.sign(ciphertext, padding.PKCS1v15(), hashes.SHA256())

    provider_pubkey = load_public_key_from_cert(PROVIDER_CERT_PATH)
    encrypted_aes_key = provider_pubkey.encrypt(aes_key, padding.PKCS1v15())

    combined = base64.b64encode(b":".join([encrypted_aes_key, ciphertext, signature]))
    return combined.decode()


def decrypt_response(response_b64: str):
    decoded = base64.b64decode(response_b64.encode())
    encrypted_key, ciphertext, signature = decoded.split(b":", 2)

    private_key = load_private_key(YOUR_PRIVKEY_PATH)
    aes_key = private_key.decrypt(encrypted_key, padding.PKCS1v15())
    iv = aes_key[:16]

    provider_public_key = load_public_key_from_cert(PROVIDER_CERT_PATH)
    provider_public_key.verify(signature, ciphertext, padding.PKCS1v15(), hashes.SHA256())

    aesgcm = AESGCM(aes_key)
    plaintext = aesgcm.decrypt(iv, ciphertext, None)
    return json.loads(plaintext.decode())

