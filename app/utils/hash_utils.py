from pathlib import Path

from fastapi import UploadFile, Request
from passlib.context import CryptContext

# Set up password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ✅ Hash password
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# ✅ Verify password
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def save_file(file: UploadFile, folder: str):
    folder_path = Path(folder)
    folder_path.mkdir(parents=True, exist_ok=True)

    file_path = folder_path / file.filename
    with file_path.open("wb") as buffer:
        buffer.write(file.file.read())

    return str(file_path)

def flash(request: Request, message: str, category: str = "info"):
    if "_messages" not in request.session:
        request.session["_messages"] = []
    request.session["_messages"].append({"message": message, "category": category})

def get_messages(request: Request):
    messages = request.session.pop("_messages", [])
    return [(msg["message"], msg["category"]) for msg in messages]
