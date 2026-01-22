from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List
import os
import io
from jose import jwt, JWTError

from database import get_db
from models import User, Report, Notification, AuditLog
from schemas import ReportResponse, ReportCreate
from auth import get_current_active_user, require_role, create_download_token, SECRET_KEY, ALGORITHM
from encryption import encrypt_file, decrypt_file, verify_file_integrity, generate_secure_filename

router = APIRouter()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", response_model=ReportResponse)
async def upload_report(
    patient_id: int = Form(...),
    test_type: str = Form(...),
    test_date: datetime = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_role("LAB")),
    db: Session = Depends(get_db)
):
    """Upload encrypted lab report (LAB users only)"""
    
    # Verify patient exists
    patient = db.query(User).filter(User.id == patient_id, User.role == "PATIENT").first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )
    
    # Validate file type
    allowed_types = ["application/pdf", "image/jpeg", "image/png"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF and image files are allowed"
        )
    
    # Read and encrypt file
    file_content = await file.read()
    encrypted_content, file_hash = encrypt_file(file_content)
    
    # Generate secure filename
    secure_filename = generate_secure_filename(file.filename)
    file_path = os.path.join(UPLOAD_DIR, secure_filename)
    
    # Save encrypted file
    with open(file_path, "wb") as f:
        f.write(encrypted_content)
    
    # Create report record
    db_report = Report(
        patient_id=patient_id,
        lab_id=current_user.id,
        test_type=test_type,
        test_date=test_date,
        file_path=file_path,
        file_hash=file_hash
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)
    
    # Create notification for patient
    notification = Notification(
        user_id=patient_id,
        message=f"New {test_type} report available from {current_user.full_name}"
    )
    db.add(notification)
    
    # Log upload
    audit_log = AuditLog(
        user_id=current_user.id,
        action="UPLOAD",
        resource_type="REPORT",
        resource_id=db_report.id
    )
    db.add(audit_log)
    db.commit()
    
    return db_report

@router.get("/my-reports", response_model=List[ReportResponse])
def get_my_reports(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get reports for current user (patients see their reports, labs see uploaded reports)"""
    
    if current_user.role == "PATIENT":
        reports = db.query(Report).filter(Report.patient_id == current_user.id).all()
    else:  # LAB
        reports = db.query(Report).filter(Report.lab_id == current_user.id).all()
    
    return reports

@router.get("/{report_id}/download-token")
def get_download_token(
    report_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get time-limited download token for report"""
    
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found"
        )
    
    # Verify ownership
    if current_user.role == "PATIENT" and report.patient_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    elif current_user.role == "LAB" and report.lab_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Generate download token (5 minutes expiry)
    download_token = create_download_token(report_id, current_user.id)
    
    return {"download_token": download_token, "expires_in": 300}  # 5 minutes

@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    token: str,
    db: Session = Depends(get_db)
):
    """Download report using time-limited token"""
    
    try:
        # Verify download token
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        token_report_id = payload.get("report_id")
        token_user_id = payload.get("user_id")
        token_type = payload.get("type")
        
        if token_type != "download" or token_report_id != report_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid download token"
            )
            
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired download token"
        )
    
    # Get report
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found"
        )
    
    # Read and decrypt file
    try:
        with open(report.file_path, "rb") as f:
            encrypted_content = f.read()
        
        decrypted_content = decrypt_file(encrypted_content)
        
        # Verify integrity
        if not verify_file_integrity(decrypted_content, report.file_hash):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="File integrity check failed"
            )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error reading file"
        )
    
    # Log download
    audit_log = AuditLog(
        user_id=token_user_id,
        action="DOWNLOAD",
        resource_type="REPORT",
        resource_id=report_id
    )
    db.add(audit_log)
    db.commit()
    
    # Return file as streaming response
    return StreamingResponse(
        io.BytesIO(decrypted_content),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=report_{report_id}.pdf"}
    )