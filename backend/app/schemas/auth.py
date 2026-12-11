"""Authentication and User Profile Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


LANG_PATTERN = "^(en|hi|bn|te|mr|ta|gu|kn|ml|pa|or|as|ur)$"


class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    preferred_language: str = Field(default="en", pattern=LANG_PATTERN)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserProfileSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    age: Optional[int] = Field(default=None, ge=0, le=120)
    annual_income: Optional[float] = Field(default=None, ge=0)
    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    occupation: Optional[str] = Field(default=None, max_length=100)
    employment_status: Optional[str] = Field(default=None, max_length=100)
    education: Optional[str] = Field(default=None, max_length=100)
    gender: Optional[str] = Field(default=None, max_length=30)
    social_category: Optional[str] = Field(default=None, max_length=40)
    disability_status: Optional[bool] = None
    marital_status: Optional[str] = Field(default=None, max_length=40)
    land_ownership: Optional[bool] = None
    is_income_tax_payer: Optional[bool] = None
    owns_pucca_house: Optional[bool] = None
    extra_attributes: Dict[str, Any] = Field(default_factory=dict)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    preferred_language: str
    role: str
    created_at: datetime
    profile: Optional[UserProfileSchema] = None
    profile_completion: int = 0


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_language: Optional[str] = Field(default=None, pattern=LANG_PATTERN)
    profile: Optional[UserProfileSchema] = None
