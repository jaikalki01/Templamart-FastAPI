from datetime import datetime, timedelta
from jose import JWTError, jwt
from fastapi import HTTPException, Depends,Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import or_, and_
from sqlalchemy.orm import Session
from starlette import status
from starlette.responses import RedirectResponse

from app.models.models import User, ApiMerchantCredential
#from app.crud.authenticate import get_user
from app.utils.database import get_db
from app.utils.hash_utils import verify_password


# ✅ Get Current User from Token
from jose import JWTError, ExpiredSignatureError
import pytz

# Set India time zone (IST)
india_tz = pytz.timezone('Asia/Kolkata')

# ✅ JWT Config
SECRET_KEY = "youggigigi867564secret_key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 180

# ✅ OAuth2 Password Bearer (For Token Auth)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/gateway/login")

def verify_secret_key(provided_key: str, stored_key: str) -> bool:
    return provided_key == stored_key


def get_user(db: Session, username: str = None):
    query = db.query(User)

    if username:
        query = query.filter(
            and_(User.kyc_verified==True,
            or_(
                User.username == username,
                User.email == username
            ))
        )

    user = query.first()
    #print(f"User found: {user}")  # ✅ Add this for debugging
    return user

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def authenticate_user(db: Session, username: str, password: str,client_id: str, secret_key: str):
    user = get_user(db, username=username)
    credential = db.query(ApiMerchantCredential).filter(ApiMerchantCredential.client_id == client_id).first()

    if not user:
        #print("User not found!")
        return None
    if not verify_password(password, user.password):
        #print("Password verification failed!")
        return None
    if not verify_secret_key(secret_key, credential.secret_key):  # 🔐 hash comparison
        return None
    #print(f"Authenticated user: {user.username}")  # ✅ Add this to check if authenticated
    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception

    except ExpiredSignatureError:
        # 🛑 Token expired - send specific error to frontend
        raise HTTPException(
            status_code=401,
            detail="Token expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError:
        raise credentials_exception

    user = get_user(db, username=username)
    if user is None:
        raise credentials_exception

    return user


