from datetime import datetime, timedelta
from jose import JWTError, jwt
from fastapi import HTTPException, Depends,Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import or_
from sqlalchemy.orm import Session
from starlette import status
from starlette.responses import RedirectResponse

from app.models.models import User
#from app.crud.authenticate import get_user
from app.utils.database import get_db
from app.utils.hash_utils import verify_password

import pytz

# Set India time zone (IST)
india_tz = pytz.timezone('Asia/Kolkata')

# ✅ JWT Config
SECRET_KEY = "youggigigi867564secret_key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 180

# ✅ OAuth2 Password Bearer (For Token Auth)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_user(db: Session, username: str = None):
    query = db.query(User)

    if username:
        query = query.filter(
            or_(
                User.username == username,
                User.email == username
            )
        )

    user = query.first()
    #print(f"User found: {user}")  # ✅ Add this for debugging
    return user
# ✅ Generate JWT Token
def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    #print(f"Token payload: {to_encode}")  # ✅ Check the payload before encoding
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


# ✅ Authenticate User with Username and Password
def authenticate_user(db: Session, username: str, password: str):
    user = get_user(db, username=username)
    if not user:
        #print("User not found!")
        return None
    if not verify_password(password, user.password):
        #print("Password verification failed!")
        return None
    #print(f"Authenticated user: {user.username}")  # ✅ Add this to check if authenticated
    return user


# ✅ Get Current User from Token
from jose import JWTError, ExpiredSignatureError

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


# ✅ Check Role Permission (Admin, Seller, User)
def check_user_role(required_role: int):
    def role_checker(user: User = Depends(get_current_user)):
        if user.role != required_role:
            raise HTTPException(status_code=403, detail="Access denied. Insufficient permissions")
        return user
    return role_checker


def api_admin_required(user: User = Depends(get_current_user)):
    if user.role != 3:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Admins only"
        )
    return user


# Role Check Decorator for Sellers
def api_seller_required(user: User = Depends(get_current_user)):
    if user.role != 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Sellers only"
        )
    return user

"""def login_required(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("user")
    user = get_user(db, username=username)
    if not user:
        # ✅ Redirect to login if not authenticated
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    return user
    #return {"user": user, "role": role}
"""
# Role Check Decorator for Users
def user_required(user: User = Depends(get_current_user)):
    if user.role != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Users only"
        )
    return user



def login_required(request: Request, db: Session = Depends(get_db)) -> User:
    user = request.session.get("user")

    if not user:
        # ✅ Redirect if no session
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

    # ✅ Get the user from DB
    user = get_user(db, username=user)

    if not user:
        # ✅ Redirect if user not found
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

    return user

def admin_required(user: User = Depends(login_required)):
    if not user:
        # ✅ Redirect to home if not admin
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

    return user


# ✅ Seller Role Check
def seller_required(user: User = Depends(login_required)):

    if not user:
        # ✅ Redirect to home if not seller
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

    return user

