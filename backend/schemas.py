from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List
from models import UserRole

# User schemas
class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# Auth schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

# Report schemas
class ReportBase(BaseModel):
    test_type: str
    test_date: datetime

class ReportCreate(ReportBase):
    patient_id: int

class ReportResponse(ReportBase):
    id: int
    patient_id: int
    lab_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Lab Value schemas
class LabValueBase(BaseModel):
    test_name: str
    value: float
    unit: str
    reference_range: Optional[str] = None
    test_date: datetime

class LabValueCreate(LabValueBase):
    patient_id: int

class LabValueResponse(LabValueBase):
    id: int
    patient_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Analytics schemas
class TrendAnalysis(BaseModel):
    trend: str  # "improving", "worsening", "stable"
    anomaly_detected: bool
    recommended_followup: List[str]

class PatientSummary(BaseModel):
    patient_id: int
    recent_tests: List[str]
    risk_flags: List[str]
    trend_analysis: TrendAnalysis

# Notification schemas
class NotificationResponse(BaseModel):
    id: int
    message: str
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True