from sqlalchemy.orm import Session
from app.models.models import User
from app.schemas.user_schemas import UserCreate
from app.utils.hash_utils import hash_password


# ✅ Create a new user
def create_user(db: Session, user: UserCreate):
    hashed_password = hash_password(user.password)
    new_user = User(
        username=user.username,
        email=user.email,
        password=hashed_password,
        full_name=user.full_name,
        phone_number=user.phone_number,
        role=1
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


# ✅ Get user by ID
def get_user_by_username(db: Session, username: int):
    return db.query(User).filter(User.username == username, User.role==1).first()


# ✅ Get user by email
def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email, User.role==1).first()
