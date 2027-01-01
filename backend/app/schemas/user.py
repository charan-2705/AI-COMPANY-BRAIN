from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


class UserBase(BaseModel):
    name: str
    email: EmailStr


class UserCreate(UserBase):
    model_config = ConfigDict(extra="forbid")
    password: str

    @field_validator("password")
    @classmethod
    def valid_password(cls, value):
        if len(value) < 8 or len(value.encode()) > 72:
            raise ValueError("Use at least 8 characters and at most 72 UTF-8 bytes")
        return value


class UserResponse(UserBase):
    id: int
    role: str
    model_config = ConfigDict(from_attributes=True)
