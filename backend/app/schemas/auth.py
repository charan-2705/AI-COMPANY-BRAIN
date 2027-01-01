from pydantic import BaseModel, EmailStr
from app.schemas.user import UserResponse


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: str | None = None

class GoogleLoginRequest(BaseModel):
    credential: str
