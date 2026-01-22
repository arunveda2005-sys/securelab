from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Float
from sqlalchemy.relationship import relationship
from sqlalchemy.sql import func
from database import Base
from enum import Enum

class UserRole(str, Enum):
    PATIENT = "PATIENT"
    LAB = "LAB"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # PATIENT or LAB
    full_name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    reports = relationship("Report", back_populates="patient", foreign_keys="Report.patient_id")
    uploaded_reports = relationship("Report", back_populates="lab", foreign_keys="Report.lab_id")
    notifications = relationship("Notification", back_populates="user")
    lab_values = relationship("LabValue", back_populates="patient")

class Report(Base):
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    lab_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    test_type = Column(String, nullable=False)
    test_date = Column(DateTime(timezone=True), nullable=False)
    file_path = Column(String, nullable=False)  # Encrypted file path
    file_hash = Column(String, nullable=False)  # SHA-256 for integrity
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    patient = relationship("User", back_populates="reports", foreign_keys=[patient_id])
    lab = relationship("User", back_populates="uploaded_reports", foreign_keys=[lab_id])

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="notifications")

class LabValue(Base):
    __tablename__ = "lab_values"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    test_name = Column(String, nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String, nullable=False)
    reference_range = Column(String)  # e.g., "70-100 mg/dL"
    test_date = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    patient = relationship("User", back_populates="lab_values")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String, nullable=False)  # LOGIN, UPLOAD, DOWNLOAD, VIEW
    resource_type = Column(String)  # REPORT, USER
    resource_id = Column(Integer)
    ip_address = Column(String)
    user_agent = Column(Text)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())