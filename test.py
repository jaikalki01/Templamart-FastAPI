import os, json, base64, httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography import x509
from cryptography.hazmat.backends import default_backend

# === Config ===
PRIVATE_KEY_FILE = "domain_private_key.pem"
PUBLIC_CERT_FILE = "sabpaisa.crt"
API_KEY = "cbab7836c8ab42369fe17f3547fbdbd2"
URL = "https://stage-paymentlinks.sabpaisa.in/api/link/"

# === Load Keys ===
def load_private(path): return serialization.load_pem_private_key(open(path,"rb").read(), None)
def load_public(path):
    cert = x509.load_pem_x509_certificate(open(path,"rb").read(), default_backend())
    return cert.public_key()

PRIVATE_KEY = load_private(PRIVATE_KEY_FILE)
SABPAISA_PUBLIC_KEY = load_public(PUBLIC_CERT_FILE)


# === Encrypt and Sign ===
def encrypt_link_data(payload):
    print("➡️ Original Payload:")
    print(json.dumps(payload, indent=2))

    # Step 1: Convert to compact JSON
    data = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    print(f"📝 JSON-encoded (sorted) payload:\n{data.decode()}")

    # Step 2: Generate AES Key and Nonce
    aes_key = os.urandom(32)
    nonce = os.urandom(12)
    print(f"🔑 AES Key (base64): {base64.b64encode(aes_key).decode()}")
    print(f"🧬 Nonce (IV - base64): {base64.b64encode(nonce).decode()}")

    # Step 3: AES-GCM Encryption
    aesgcm = AESGCM(aes_key)
    ciphertext = aesgcm.encrypt(nonce, data, None)
    print(f"🔒 Ciphertext (base64): {base64.b64encode(ciphertext).decode()}")

    # Step 4: Sign Ciphertext
    signature = PRIVATE_KEY.sign(
        ciphertext,
        padding.PKCS1v15(),
        hashes.SHA256()
    )
    print(f"✍️ Signature (base64): {base64.b64encode(signature).decode()}")

    # Step 5: Encrypt AES Key with SabPaisa's public key
    enc_key = SABPAISA_PUBLIC_KEY.encrypt(
        aes_key,
        padding.PKCS1v15()
    )
    print(f"🔐 Encrypted AES Key (base64): {base64.b64encode(enc_key).decode()}")

    # Step 6: Bundle it all together
    part1 = base64.b64encode(enc_key).decode()
    part2 = base64.b64encode(nonce + ciphertext).decode()
    part3 = base64.b64encode(signature).decode()
    final_payload = f"{part1}:{part2}:{part3}"

    print("\n📦 Final Encrypted Payload (link_data):")
    print(final_payload)

    return final_payload

# === Decrypt Response ===
def decrypt_response_data(enc_response):
    k, c, s = enc_response.split(":")
    aes_key = PRIVATE_KEY.decrypt(base64.b64decode(k), padding.PKCS1v15())
    raw = base64.b64decode(c)
    nonce, ciphertext = raw[:12], raw[12:]
    SABPAISA_PUBLIC_KEY.verify(base64.b64decode(s), ciphertext, padding.PKCS1v15(), hashes.SHA256())
    return json.loads(AESGCM(aes_key).decrypt(nonce, ciphertext, None))

# === Main ===
def main():
    link_payload = {
        "client_request_id": "test123",  # ✅ Alphanumeric, unique
        "payer_name": "Shyamveer",
        "valid_from": "2024-01-12 12:25:00",
        "valid_to": "2024-01-13 14:56:00",
        "payer_account_number": "9999999999",
        "total_amount": 10,
        "purpose": "testing",
        "is_link_date_validity": True,
        "is_partial_payment_accepted": True
    }

    encrypted = encrypt_link_data(link_payload)
    headers = {"api-key": API_KEY, "Content-Type": "application/json"}

    # ✅ Correct key: link_data
    resp = httpx.post(URL, json={"link_data": encrypted}, headers=headers)

    print("Response:", resp.status_code, resp.text)

    if "response_data" in resp.json():
        print("Decrypting response...")
        print(json.dumps(decrypt_response_data(resp.json()["response_data"]), indent=2))
    else:
        print("No response_data — likely invalid encryption.")


if __name__ == "__main__":
    main()


