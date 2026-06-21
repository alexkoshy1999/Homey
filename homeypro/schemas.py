from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
from datetime import date, datetime
import re


class ServiceRequestCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=50, description="Service category name")
    title: str = Field(..., min_length=5, max_length=200, description="Description of the issue")
    date: str = Field(..., description="Preferred date (YYYY-MM-DD)")
    time: str = Field(..., description="Preferred time slot")
    address_id: Optional[int] = None
    save_address: Optional[bool] = False
    line1: Optional[str] = None
    line2: Optional[str] = None
    pincode: Optional[str] = None
    area: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("category")
    @classmethod
    def validate_category(cls, v):
        return v

    @field_validator("date")
    @classmethod
    def validate_date(cls, v):
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValueError("Date must be in YYYY-MM-DD format")
        return v

    @field_validator("time")
    @classmethod
    def validate_time(cls, v):
        if not re.match(r"^\d{1,2}:\d{2}\s*(AM|PM)$", v.upper()):
            raise ValueError("Time must be like '10:30 AM' or '2:00 PM'")
        return v.upper()


class ServiceRequestUpdate(BaseModel):
    status: str = Field(..., description="New status for the request")
    admin_comment: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        allowed = ["Assigned", "Contacting Technician", "In Progress", "Completed", "Cancelled"]
        if v not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(allowed)}")
        return v


class ServiceRequestResponse(BaseModel):
    id: int
    category: str
    title: str
    date: str
    time: str
    status: str
    user_name: Optional[str] = None
    attachments: Optional[str] = None

    model_config = {"from_attributes": True}


class ServiceListResponse(BaseModel):
    total: int
    services: List[str]


class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Full name")
    email: str = Field(..., description="Email address")
    password: str = Field(..., min_length=4, max_length=100, description="Password")
    confirm_password: str = Field(..., description="Confirm password")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        if "@" not in v or "." not in v:
            raise ValueError("Invalid email address")
        return v.lower().strip()

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v


class UserResponse(BaseModel):
    id: int
    name: str
    phone: str
    email: Optional[str] = None
    profile_pic: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=4, max_length=100)
    confirm_password: str = Field(..., min_length=4, max_length=100)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v, info):
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class AddressCreate(BaseModel):
    line1: str = Field(..., min_length=1, max_length=200)
    line2: Optional[str] = Field(None, max_length=200)
    pincode: str = Field(..., min_length=1, max_length=10)
    area: str = Field(..., min_length=1, max_length=100)
    city: str = Field(..., min_length=1, max_length=100)
    district: str = Field(..., min_length=1, max_length=100)
    state: str = Field(..., min_length=1, max_length=100)
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class AddressResponse(BaseModel):
    id: int
    line1: str
    line2: Optional[str] = None
    pincode: str
    area: str
    city: str
    district: str
    state: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    model_config = {"from_attributes": True}


class ServiceProviderCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., description="Email address")
    phone: str = Field(..., min_length=10, max_length=20)
    business_name: str = Field(..., min_length=2, max_length=200)
    services_offered: str = Field(..., min_length=2, max_length=500)
    address: str = Field(..., min_length=5, max_length=500)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        if "@" not in v or "." not in v:
            raise ValueError("Invalid email address")
        return v.lower().strip()


class ServiceProviderResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    business_name: str
    services_offered: str
    address: str
    kyc_doc_path: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LocationSuggestion(BaseModel):
    pincode: str
    area: str
    city: str
    district: str
    state: str
