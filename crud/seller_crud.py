from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.models import User, ROLE_MAPPING
from app.schemas.seller_schemas import SellerCreate
from app.utils.hash_utils import hash_password


# ✅ Create a new user
def create_seller(db: Session, user: SellerCreate):
    if db.query(User).filter((User.username == user.username) | (User.email == user.email)).first():
        raise HTTPException(status_code=400, detail="Username or Email already exists")


    hashed_password = hash_password(user.password)
    new_user = User(
        username=user.username,
        email=user.email,
        password=hashed_password,
        full_name=user.full_name,
        phone_number=user.phone_number,
        role=2
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


# ✅ Get user by ID
def get_seller_by_username(db: Session, username: str):
    return db.query(User).filter(User.username == username, User.role==2).first()


# ✅ Get user by email
def get_seller_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email, User.role==2).first()
