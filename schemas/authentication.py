from typing import Optional

from pydantic import BaseModel



class UserLogin(BaseModel):
    username: str
    password: str

# ✅ Token Data
class Token(BaseModel):
    access_token: str
    token_type: str
    user_role: Optional[str] = None


    @classmethod
    def from_user(cls, access_token: str, token_type: str, role: int):
        """Map role using if-else conditions."""
        if role == 1:
            mapped_role = "user"
        elif role == 2:
            mapped_role = "seller"
        elif role == 3:
            mapped_role = "admin"
        else:
            mapped_role = "unknown"

        return cls(
            access_token=access_token,
            token_type=token_type,
            user_role=mapped_role
        )