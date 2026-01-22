from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from models import User, LabValue
from schemas import TrendAnalysis, PatientSummary, LabValueCreate, LabValueResponse
from auth import get_current_active_user, require_role
from analytics import LabAnalytics

router = APIRouter()

@router.post("/lab-values", response_model=LabValueResponse)
def add_lab_value(
    lab_value: LabValueCreate,
    current_user: User = Depends(require_role("LAB")),
    db: Session = Depends(get_db)
):
    """Add lab value for analytics (LAB users only)"""
    
    # Verify patient exists
    patient = db.query(User).filter(User.id == lab_value.patient_id, User.role == "PATIENT").first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )
    
    db_lab_value = LabValue(**lab_value.dict())
    db.add(db_lab_value)
    db.commit()
    db.refresh(db_lab_value)
    
    return db_lab_value

@router.get("/trends/{test_name}", response_model=TrendAnalysis)
def get_trend_analysis(
    test_name: str,
    days: int = 90,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get trend analysis for specific test (patients see their own, labs can specify patient)"""
    
    if current_user.role == "PATIENT":
        patient_id = current_user.id
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient ID required for lab users"
        )
    
    analytics = LabAnalytics(db)
    return analytics.analyze_patient_trends(patient_id, test_name, days)

@router.get("/trends/{patient_id}/{test_name}", response_model=TrendAnalysis)
def get_patient_trend_analysis(
    patient_id: int,
    test_name: str,
    days: int = 90,
    current_user: User = Depends(require_role("LAB")),
    db: Session = Depends(get_db)
):
    """Get trend analysis for specific patient and test (LAB users only)"""
    
    analytics = LabAnalytics(db)
    return analytics.analyze_patient_trends(patient_id, test_name, days)

@router.get("/summary", response_model=PatientSummary)
def get_patient_summary(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get patient summary (patients see their own)"""
    
    if current_user.role != "PATIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access their summary"
        )
    
    analytics = LabAnalytics(db)
    return analytics.get_patient_summary(current_user.id)

@router.get("/summary/{patient_id}", response_model=PatientSummary)
def get_patient_summary_by_id(
    patient_id: int,
    current_user: User = Depends(require_role("LAB")),
    db: Session = Depends(get_db)
):
    """Get patient summary by ID (LAB users only)"""
    
    analytics = LabAnalytics(db)
    return analytics.get_patient_summary(patient_id)

@router.get("/similar-patterns")
def get_similar_patterns(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get anonymized similar patient patterns for recommendations"""
    
    if current_user.role != "PATIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access pattern analysis"
        )
    
    analytics = LabAnalytics(db)
    similar_patients = analytics.find_similar_patients(current_user.id)
    
    # Return privacy-preserving recommendations
    return {
        "message": "Based on similar patient patterns",
        "recommendations": similar_patients,
        "note": "All data is anonymized and aggregated"
    }

@router.get("/lab-values", response_model=List[LabValueResponse])
def get_lab_values(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get lab values for current patient"""
    
    if current_user.role != "PATIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access their lab values"
        )
    
    lab_values = db.query(LabValue).filter(LabValue.patient_id == current_user.id).all()
    return lab_values