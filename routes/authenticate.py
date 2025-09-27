from datetime import timedelta

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse
from starlette.status import HTTP_303_SEE_OTHER
from starlette.middleware.sessions import SessionMiddleware


from app.schemas.authentication import  UserLogin, Token
from app.utils.database import get_db
from app.utils.authenticate import (
    create_access_token,
    authenticate_user,
    get_current_user,
    check_user_role, ACCESS_TOKEN_EXPIRE_MINUTES, get_user,
)

router = APIRouter()




@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    access_token = create_access_token(data={"sub": user.username, "role": user.role})

    return {"access_token": access_token, "token_type": "bearer", "role": user.role}
