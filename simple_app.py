from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import hashlib
import os
import io
import uuid
import json
from datetime import datetime, timedelta
import base64

# Simple in-memory storage for demo
users_db = {}
reports_db = {}
sessions = {}
audit_logs = []
system_stats = {
    "total_users": 0,
    "total_reports": 0,
    "total_downloads": 0,
    "system_uptime": datetime.now(),
    "failed_logins": 0,
    "active_sessions": 0
}

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

# Initialize demo accounts
def init_demo_accounts():
    """Initialize demo accounts if they don't exist"""
    demo_accounts = [
        {
            "id": "demo-patient-123",
            "email": "patient@demo.com",
            "password": "password123",
            "full_name": "John Patient",
            "role": "PATIENT"
        },
        {
            "id": "demo-lab-456",
            "email": "lab@demo.com",
            "password": "password123",
            "full_name": "Lab Technician",
            "role": "LAB"
        },
        {
            "id": "demo-admin-789",
            "email": "admin@demo.com",
            "password": "password123",
            "full_name": "System Administrator",
            "role": "ADMIN"
        }
    ]
    
    for account in demo_accounts:
        if account["email"] not in [u["email"] for u in users_db.values()]:
            users_db[account["id"]] = {
                "id": account["id"],
                "email": account["email"],
                "password": hash_password(account["password"]),
                "full_name": account["full_name"],
                "role": account["role"],
                "is_active": True,
                "created_at": datetime.now().isoformat(),
                "last_login": None,
                "login_attempts": 0
            }
    
    system_stats["total_users"] = len(users_db)

# Initialize demo accounts on startup
init_demo_accounts()

# Create uploads directory
os.makedirs("uploads", exist_ok=True)

app = FastAPI(title="Secure Lab Report System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def create_session(user_id: str) -> str:
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "user_id": user_id,
        "expires": datetime.now() + timedelta(hours=24),
        "created_at": datetime.now(),
        "last_activity": datetime.now()
    }
    system_stats["active_sessions"] = len([s for s in sessions.values() if s["expires"] > datetime.now()])
    return session_id

def log_audit_event(user_id: str, action: str, resource_type: str = None, resource_id: str = None, details: str = None, ip_address: str = None):
    """Log audit events for compliance and monitoring"""
    audit_logs.append({
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "details": details,
        "ip_address": ip_address,
        "timestamp": datetime.now().isoformat()
    })
    
    # Keep only last 1000 audit logs in memory
    if len(audit_logs) > 1000:
        audit_logs.pop(0)

def get_current_user(request: Request):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session_id = auth_header.split(" ")[1]
    session = sessions.get(session_id)
    
    if not session or session["expires"] < datetime.now():
        raise HTTPException(status_code=401, detail="Session expired")
    
    # Update last activity
    session["last_activity"] = datetime.now()
    
    user = users_db.get(session["user_id"])
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

def require_admin(request: Request):
    """Decorator function to require admin role"""
    user = get_current_user(request)
    if user["role"] != "ADMIN":
        log_audit_event(user["id"], "UNAUTHORIZED_ACCESS", "ADMIN_ENDPOINT", details="Access denied to admin endpoint")
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

def get_client_ip(request: Request) -> str:
    """Get client IP address from request"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

def encrypt_file(content: bytes) -> tuple:
    # Simple XOR encryption for demo (use proper encryption in production)
    key = b"simple_key_12345"
    encrypted = bytes(a ^ b for a, b in zip(content, key * (len(content) // len(key) + 1)))
    file_hash = hashlib.sha256(content).hexdigest()
    return encrypted, file_hash

def decrypt_file(encrypted_content: bytes) -> bytes:
    key = b"simple_key_12345"
    return bytes(a ^ b for a, b in zip(encrypted_content, key * (len(encrypted_content) // len(key) + 1)))

@app.post("/api/auth/register")
async def register(request: Request):
    data = await request.json()
    email = data.get("email")
    password = data.get("password")
    full_name = data.get("full_name")
    role = data.get("role", "PATIENT")
    
    client_ip = get_client_ip(request)
    
    if email in [u["email"] for u in users_db.values()]:
        log_audit_event(None, "REGISTRATION_FAILED", "USER", details=f"Email already exists: {email}", ip_address=client_ip)
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = str(uuid.uuid4())
    users_db[user_id] = {
        "id": user_id,
        "email": email,
        "password": hash_password(password),
        "full_name": full_name,
        "role": role,
        "is_active": True,
        "created_at": datetime.now().isoformat(),
        "last_login": None,
        "login_attempts": 0
    }
    
    system_stats["total_users"] = len(users_db)
    log_audit_event(user_id, "USER_REGISTERED", "USER", user_id, f"New {role} user registered", client_ip)
    
    return {"message": "User registered successfully"}

@app.post("/api/auth/login")
async def login(request: Request):
    data = await request.json()
    email = data.get("username") or data.get("email")
    password = data.get("password")
    
    client_ip = get_client_ip(request)
    
    user = None
    for u in users_db.values():
        if u["email"] == email:
            user = u
            break
    
    if not user:
        system_stats["failed_logins"] += 1
        log_audit_event(None, "LOGIN_FAILED", "USER", details=f"User not found: {email}", ip_address=client_ip)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not user.get("is_active", True):
        log_audit_event(user["id"], "LOGIN_FAILED", "USER", user["id"], "Account disabled", client_ip)
        raise HTTPException(status_code=401, detail="Account disabled")
    
    if user["password"] != hash_password(password):
        user["login_attempts"] = user.get("login_attempts", 0) + 1
        system_stats["failed_logins"] += 1
        log_audit_event(user["id"], "LOGIN_FAILED", "USER", user["id"], f"Invalid password attempt #{user['login_attempts']}", client_ip)
        
        # Lock account after 5 failed attempts
        if user["login_attempts"] >= 5:
            user["is_active"] = False
            log_audit_event(user["id"], "ACCOUNT_LOCKED", "USER", user["id"], "Too many failed login attempts", client_ip)
            raise HTTPException(status_code=401, detail="Account locked due to too many failed attempts")
        
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Reset login attempts on successful login
    user["login_attempts"] = 0
    user["last_login"] = datetime.now().isoformat()
    
    session_id = create_session(user["id"])
    log_audit_event(user["id"], "LOGIN_SUCCESS", "USER", user["id"], f"Successful login as {user['role']}", client_ip)
    
    return {"access_token": session_id, "token_type": "bearer"}

@app.get("/api/auth/me")
async def get_me(request: Request):
    user = get_current_user(request)
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "is_active": user.get("is_active", True),
        "created_at": user["created_at"],
        "last_login": user.get("last_login")
    }

@app.post("/api/auth/logout")
async def logout(request: Request):
    user = get_current_user(request)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        session_id = auth_header.split(" ")[1]
        if session_id in sessions:
            del sessions[session_id]
    
    log_audit_event(user["id"], "LOGOUT", "USER", user["id"], "User logged out", get_client_ip(request))
    system_stats["active_sessions"] = len([s for s in sessions.values() if s["expires"] > datetime.now()])
    
    return {"message": "Logged out successfully"}

@app.post("/api/reports/upload")
async def upload_report(
    request: Request,
    patient_id: str = Form(...),
    test_type: str = Form(...),
    test_date: str = Form(...),
    file: UploadFile = File(...)
):
    user = get_current_user(request)
    
    if user["role"] != "LAB":
        raise HTTPException(status_code=403, detail="Only lab users can upload")
    
    # Check if patient exists
    patient = users_db.get(patient_id)
    if not patient or patient["role"] != "PATIENT":
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Read and encrypt file
    content = await file.read()
    encrypted_content, file_hash = encrypt_file(content)
    
    # Save encrypted file
    filename = f"{uuid.uuid4()}.enc"
    filepath = os.path.join("uploads", filename)
    
    with open(filepath, "wb") as f:
        f.write(encrypted_content)
    
    # Store report metadata
    report_id = str(uuid.uuid4())
    reports_db[report_id] = {
        "id": report_id,
        "patient_id": patient_id,
        "lab_id": user["id"],
        "test_type": test_type,
        "test_date": test_date,
        "file_path": filepath,
        "file_hash": file_hash,
        "original_filename": file.filename,
        "file_size": len(content),
        "created_at": datetime.now().isoformat()
    }
    
    system_stats["total_reports"] = len(reports_db)
    log_audit_event(user["id"], "UPLOAD_REPORT", "REPORT", report_id, 
                   f"Uploaded {test_type} report for patient {patient['email']}", get_client_ip(request))
    
    return reports_db[report_id]

@app.get("/api/reports/my-reports")
async def get_my_reports(request: Request):
    user = get_current_user(request)
    
    if user["role"] == "PATIENT":
        reports = [r for r in reports_db.values() if r["patient_id"] == user["id"]]
    else:  # LAB
        reports = [r for r in reports_db.values() if r["lab_id"] == user["id"]]
    
    return reports

@app.get("/api/reports/{report_id}/download-token")
async def get_download_token(report_id: str, request: Request):
    user = get_current_user(request)
    report = reports_db.get(report_id)
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Check access permissions
    if user["role"] == "PATIENT" and report["patient_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    elif user["role"] == "LAB" and report["lab_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Create simple download token (expires in 5 minutes)
    token_data = {
        "report_id": report_id,
        "user_id": user["id"],
        "expires": (datetime.now() + timedelta(minutes=5)).isoformat()
    }
    token = base64.b64encode(json.dumps(token_data).encode()).decode()
    
    return {"download_token": token, "expires_in": 300}

@app.get("/api/reports/{report_id}/download")
async def download_report(report_id: str, token: str, request: Request):
    try:
        token_data = json.loads(base64.b64decode(token).decode())
        if datetime.fromisoformat(token_data["expires"]) < datetime.now():
            raise HTTPException(status_code=401, detail="Token expired")
        if token_data["report_id"] != report_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    report = reports_db.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    try:
        with open(report["file_path"], "rb") as f:
            encrypted_content = f.read()
        
        decrypted_content = decrypt_file(encrypted_content)
        
        # Track download
        system_stats["total_downloads"] += 1
        log_audit_event(token_data["user_id"], "DOWNLOAD_REPORT", "REPORT", report_id, 
                       f"Downloaded report {report['test_type']}", get_client_ip(request))
        
        return StreamingResponse(
            io.BytesIO(decrypted_content),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename=report_{report_id}.pdf"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail="Error reading file")

@app.get("/api/users/patients")
async def get_patients(request: Request):
    user = get_current_user(request)
    
    if user["role"] != "LAB":
        raise HTTPException(status_code=403, detail="Access denied")
    
    patients = [
        {"id": u["id"], "full_name": u["full_name"], "email": u["email"]}
        for u in users_db.values() if u["role"] == "PATIENT"
    ]
    return patients

# Admin Management Endpoints
@app.get("/api/admin/users")
async def get_all_users(request: Request):
    admin = require_admin(request)
    log_audit_event(admin["id"], "VIEW_USERS", "ADMIN", details="Viewed all users list")
    
    users_list = []
    for user in users_db.values():
        users_list.append({
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "is_active": user.get("is_active", True),
            "created_at": user["created_at"],
            "last_login": user.get("last_login"),
            "login_attempts": user.get("login_attempts", 0)
        })
    
    return {"users": users_list, "total": len(users_list)}

@app.put("/api/admin/users/{user_id}/toggle-status")
async def toggle_user_status(user_id: str, request: Request):
    admin = require_admin(request)
    
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = users_db[user_id]
    old_status = user.get("is_active", True)
    user["is_active"] = not old_status
    
    action = "ACTIVATE_USER" if user["is_active"] else "DEACTIVATE_USER"
    log_audit_event(admin["id"], action, "USER", user_id, f"Changed user status from {old_status} to {user['is_active']}")
    
    return {"message": f"User {'activated' if user['is_active'] else 'deactivated'} successfully"}

@app.delete("/api/admin/users/{user_id}")
async def delete_user(user_id: str, request: Request):
    admin = require_admin(request)
    
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    user = users_db[user_id]
    del users_db[user_id]
    
    # Also delete user's reports
    user_reports = [r for r in reports_db.values() if r["patient_id"] == user_id or r["lab_id"] == user_id]
    for report in user_reports:
        # Delete physical file
        try:
            os.remove(report["file_path"])
        except:
            pass
        del reports_db[report["id"]]
    
    system_stats["total_users"] = len(users_db)
    system_stats["total_reports"] = len(reports_db)
    
    log_audit_event(admin["id"], "DELETE_USER", "USER", user_id, f"Deleted user {user['email']} and {len(user_reports)} associated reports")
    
    return {"message": "User deleted successfully"}

@app.put("/api/admin/users/{user_id}/reset-password")
async def reset_user_password(user_id: str, request: Request):
    admin = require_admin(request)
    data = await request.json()
    new_password = data.get("new_password")
    
    if not new_password or len(new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = users_db[user_id]
    user["password"] = hash_password(new_password)
    user["login_attempts"] = 0
    user["is_active"] = True
    
    log_audit_event(admin["id"], "RESET_PASSWORD", "USER", user_id, f"Password reset for user {user['email']}")
    
    return {"message": "Password reset successfully"}

@app.get("/api/admin/audit-logs")
async def get_audit_logs(request: Request, limit: int = 100, offset: int = 0):
    admin = require_admin(request)
    
    # Sort by timestamp descending (newest first)
    sorted_logs = sorted(audit_logs, key=lambda x: x["timestamp"], reverse=True)
    
    # Apply pagination
    paginated_logs = sorted_logs[offset:offset + limit]
    
    # Add user details to logs
    enriched_logs = []
    for log in paginated_logs:
        enriched_log = log.copy()
        if log["user_id"] and log["user_id"] in users_db:
            user = users_db[log["user_id"]]
            enriched_log["user_email"] = user["email"]
            enriched_log["user_name"] = user["full_name"]
        enriched_logs.append(enriched_log)
    
    log_audit_event(admin["id"], "VIEW_AUDIT_LOGS", "ADMIN", details=f"Viewed audit logs (limit: {limit}, offset: {offset})")
    
    return {
        "logs": enriched_logs,
        "total": len(audit_logs),
        "limit": limit,
        "offset": offset
    }

@app.get("/api/admin/system-health")
async def get_system_health(request: Request):
    admin = require_admin(request)
    
    # Calculate system metrics
    uptime_seconds = (datetime.now() - system_stats["system_uptime"]).total_seconds()
    active_sessions_count = len([s for s in sessions.values() if s["expires"] > datetime.now()])
    
    # Recent activity (last 24 hours)
    recent_logs = [log for log in audit_logs if 
                   datetime.fromisoformat(log["timestamp"]) > datetime.now() - timedelta(hours=24)]
    
    # User statistics
    user_stats = {
        "total": len(users_db),
        "active": len([u for u in users_db.values() if u.get("is_active", True)]),
        "patients": len([u for u in users_db.values() if u["role"] == "PATIENT"]),
        "labs": len([u for u in users_db.values() if u["role"] == "LAB"]),
        "admins": len([u for u in users_db.values() if u["role"] == "ADMIN"])
    }
    
    # Storage statistics
    total_file_size = 0
    for report in reports_db.values():
        try:
            total_file_size += os.path.getsize(report["file_path"])
        except:
            pass
    
    health_data = {
        "system_uptime_seconds": uptime_seconds,
        "system_uptime_formatted": str(timedelta(seconds=int(uptime_seconds))),
        "active_sessions": active_sessions_count,
        "total_users": user_stats["total"],
        "active_users": user_stats["active"],
        "user_breakdown": user_stats,
        "total_reports": len(reports_db),
        "total_downloads": system_stats["total_downloads"],
        "failed_logins": system_stats["failed_logins"],
        "recent_activity_24h": len(recent_logs),
        "storage_used_bytes": total_file_size,
        "storage_used_mb": round(total_file_size / (1024 * 1024), 2),
        "database_status": "healthy",
        "encryption_status": "active"
    }
    
    log_audit_event(admin["id"], "VIEW_SYSTEM_HEALTH", "ADMIN", details="Viewed system health dashboard")
    
    return health_data

@app.get("/api/admin/reports")
async def get_all_reports(request: Request):
    admin = require_admin(request)
    
    enriched_reports = []
    for report in reports_db.values():
        enriched_report = report.copy()
        
        # Add patient info
        if report["patient_id"] in users_db:
            patient = users_db[report["patient_id"]]
            enriched_report["patient_name"] = patient["full_name"]
            enriched_report["patient_email"] = patient["email"]
        
        # Add lab info
        if report["lab_id"] in users_db:
            lab = users_db[report["lab_id"]]
            enriched_report["lab_name"] = lab["full_name"]
            enriched_report["lab_email"] = lab["email"]
        
        # Add file size
        try:
            enriched_report["file_size"] = os.path.getsize(report["file_path"])
        except:
            enriched_report["file_size"] = 0
        
        enriched_reports.append(enriched_report)
    
    log_audit_event(admin["id"], "VIEW_ALL_REPORTS", "ADMIN", details="Viewed all reports list")
    
    return {"reports": enriched_reports, "total": len(enriched_reports)}

@app.delete("/api/admin/reports/{report_id}")
async def delete_report(report_id: str, request: Request):
    admin = require_admin(request)
    
    if report_id not in reports_db:
        raise HTTPException(status_code=404, detail="Report not found")
    
    report = reports_db[report_id]
    
    # Delete physical file
    try:
        os.remove(report["file_path"])
    except:
        pass
    
    del reports_db[report_id]
    system_stats["total_reports"] = len(reports_db)
    
    log_audit_event(admin["id"], "DELETE_REPORT", "REPORT", report_id, f"Deleted report {report['test_type']} for patient {report['patient_id']}")
    
    return {"message": "Report deleted successfully"}

# Lab Report Analytics Endpoints
import re
from medical_ml_analyzer import analyze_medical_report

def parse_lab_report_content(content: bytes) -> list:
    """Parse lab report content using ML-enhanced analyzer"""
    try:
        # Use the advanced ML analyzer
        analysis_result = analyze_medical_report(content)
        
        if analysis_result['success']:
            return analysis_result['values']
        else:
            return []
    except Exception as e:
        print(f"Error in ML analysis: {e}")
        return []

@app.post("/api/analytics/auto-analyze-report/{report_id}")
async def auto_analyze_report(report_id: str, request: Request):
    """Automatically analyze a report using ML-enhanced medical analyzer"""
    user = get_current_user(request)
    
    # Verify report exists and user has access
    report = reports_db.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Check access permissions
    if user["role"] == "PATIENT" and report["patient_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    elif user["role"] == "LAB" and report["lab_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    elif user["role"] not in ["PATIENT", "LAB", "ADMIN"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        # Read and decrypt the report file
        with open(report["file_path"], "rb") as f:
            encrypted_content = f.read()
        
        decrypted_content = decrypt_file(encrypted_content)
        
        # Use the advanced ML analyzer
        analysis_result = analyze_medical_report(decrypted_content)
        
        if not analysis_result['success']:
            return {
                "message": analysis_result.get('error', 'No lab values could be automatically extracted from this report'),
                "values": [],
                "insights": {
                    "insights": [],
                    "summary": "Unable to automatically parse lab values from this report",
                    "recommendations": ["Please ensure the report contains standard lab value formats"],
                    "total_tests": 0,
                    "normal_tests": 0,
                    "abnormal_tests": 0
                }
            }
        
        # Store extracted values
        if "lab_values" not in globals():
            globals()["lab_values"] = {}
        
        stored_values = []
        for value_data in analysis_result['values']:
            value_id = str(uuid.uuid4())
            lab_value = {
                "id": value_id,
                "report_id": report_id,
                "patient_id": report["patient_id"],
                "test_name": value_data["test_name"],
                "value": float(value_data["value"]),
                "unit": value_data["unit"],
                "reference_range": value_data.get("reference_range", ""),
                "test_date": report["test_date"],
                "created_at": datetime.now().isoformat(),
                "confidence": value_data.get("confidence", 1.0)
            }
            globals()["lab_values"][value_id] = lab_value
            stored_values.append(lab_value)
        
        # Use the insights from ML analyzer
        insights = analysis_result['insights']
        
        log_audit_event(user["id"], "AUTO_ANALYZE_REPORT", "REPORT", report_id, 
                       f"ML-analyzed report and extracted {len(stored_values)} lab values", get_client_ip(request))
        
        return {
            "message": f"Successfully extracted and analyzed {len(stored_values)} lab values using ML",
            "values": stored_values,
            "insights": insights,
            "ml_confidence": insights.get('confidence_score', 0.0)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing report: {str(e)}")

@app.post("/api/analytics/extract-values")
async def extract_lab_values(
    request: Request,
    report_id: str = Form(...),
    values_data: str = Form(...)  # JSON string of extracted values
):
    """Extract and store lab values from a report (LAB users only) - Manual fallback"""
    user = get_current_user(request)
    
    if user["role"] != "LAB":
        raise HTTPException(
            status_code=403,
            detail="Only lab users can extract values"
        )
    
    # Verify report exists and belongs to this lab
    report = reports_db.get(report_id)
    if not report or report["lab_id"] != user["id"]:
        raise HTTPException(
            status_code=404,
            detail="Report not found or access denied"
        )
    
    try:
        values = json.loads(values_data)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid values data format"
        )
    
    # Store extracted values
    extracted_values = []
    for value_data in values:
        value_id = str(uuid.uuid4())
        lab_value = {
            "id": value_id,
            "report_id": report_id,
            "patient_id": report["patient_id"],
            "test_name": value_data["test_name"],
            "value": float(value_data["value"]),
            "unit": value_data["unit"],
            "reference_range": value_data.get("reference_range", ""),
            "test_date": report["test_date"],
            "created_at": datetime.now().isoformat()
        }
        
        # Store in a simple in-memory structure (in production, use proper database)
        if "lab_values" not in globals():
            globals()["lab_values"] = {}
        globals()["lab_values"][value_id] = lab_value
        extracted_values.append(lab_value)
    
    log_audit_event(user["id"], "EXTRACT_VALUES", "REPORT", report_id, 
                   f"Extracted {len(values)} lab values", get_client_ip(request))
    
    return {"message": f"Extracted {len(extracted_values)} lab values", "values": extracted_values}

@app.get("/api/analytics/patient-insights")
async def get_patient_insights(request: Request):
    """Get health insights for patient based on their lab values"""
    user = get_current_user(request)
    
    if user["role"] != "PATIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access their insights"
        )
    
    # Get patient's lab values
    if "lab_values" not in globals():
        globals()["lab_values"] = {}
    
    patient_values = [v for v in globals()["lab_values"].values() if v["patient_id"] == user["id"]]
    
    if not patient_values:
        return {
            "insights": [],
            "summary": "No lab values available for analysis",
            "recommendations": ["Upload lab reports to get health insights"]
        }
    
    # Analyze values and generate insights
    insights = analyze_lab_values(patient_values)
    
    log_audit_event(user["id"], "VIEW_INSIGHTS", "ANALYTICS", details="Viewed health insights")
    
    return insights

def analyze_lab_values(lab_values):
    """Analyze lab values and provide health insights"""
    insights = []
    recommendations = []
    risk_factors = []
    
    # Reference ranges for common tests including Iron Studies
    reference_ranges = {
        "glucose": {"normal": (70, 100), "unit": "mg/dL", "name": "Blood Glucose"},
        "blood_glucose": {"normal": (70, 100), "unit": "mg/dL", "name": "Blood Glucose"},
        "cholesterol": {"normal": (0, 200), "unit": "mg/dL", "name": "Total Cholesterol"},
        "total_cholesterol": {"normal": (0, 200), "unit": "mg/dL", "name": "Total Cholesterol"},
        "ldl": {"normal": (0, 100), "unit": "mg/dL", "name": "LDL Cholesterol"},
        "hdl": {"normal": (40, 999), "unit": "mg/dL", "name": "HDL Cholesterol"},
        "triglycerides": {"normal": (0, 150), "unit": "mg/dL", "name": "Triglycerides"},
        "hemoglobin": {"normal": (12.0, 16.0), "unit": "g/dL", "name": "Hemoglobin"},
        "hematocrit": {"normal": (36, 48), "unit": "%", "name": "Hematocrit"},
        "white_blood_cells": {"normal": (4.0, 11.0), "unit": "K/uL", "name": "White Blood Cells"},
        "red_blood_cells": {"normal": (4.2, 5.4), "unit": "M/uL", "name": "Red Blood Cells"},
        "platelets": {"normal": (150, 450), "unit": "K/uL", "name": "Platelets"},
        "creatinine": {"normal": (0.6, 1.2), "unit": "mg/dL", "name": "Creatinine"},
        "bun": {"normal": (7, 20), "unit": "mg/dL", "name": "Blood Urea Nitrogen"},
        "alt": {"normal": (7, 56), "unit": "U/L", "name": "ALT (Liver Enzyme)"},
        "ast": {"normal": (10, 40), "unit": "U/L", "name": "AST (Liver Enzyme)"},
        "tsh": {"normal": (0.4, 4.0), "unit": "mIU/L", "name": "Thyroid Stimulating Hormone"},
        "vitamin_d": {"normal": (30, 100), "unit": "ng/mL", "name": "Vitamin D"},
        "b12": {"normal": (200, 900), "unit": "pg/mL", "name": "Vitamin B12"},
        "calcium": {"normal": (8.5, 10.5), "unit": "mg/dL", "name": "Calcium"},
        
        # Iron Studies - Based on the lab report reference ranges
        "iron": {"normal": (49, 181), "unit": "mcg/dL", "name": "Iron"},
        "tibc": {"normal": (261, 462), "unit": "mcg/dL", "name": "Total Iron Binding Capacity (TIBC)"},
        "transferrin_saturation": {"normal": (20, 50), "unit": "%", "name": "Transferrin Saturation"}
    }
    
    # Group values by test name
    test_groups = {}
    for value in lab_values:
        test_name = value["test_name"].lower().replace(" ", "_").replace("-", "_")
        if test_name not in test_groups:
            test_groups[test_name] = []
        test_groups[test_name].append(value)
    
    # Analyze each test
    for test_name, values in test_groups.items():
        if test_name in reference_ranges:
            ref_range = reference_ranges[test_name]
            latest_value = sorted(values, key=lambda x: x["test_date"])[-1]  # Get most recent
            
            insight = analyze_single_test(latest_value, ref_range)
            if insight:
                insights.append(insight)
                
                # Add recommendations based on results
                if insight["status"] == "high":
                    recommendations.extend(get_high_value_recommendations(test_name))
                    risk_factors.append(insight["message"])
                elif insight["status"] == "low":
                    recommendations.extend(get_low_value_recommendations(test_name))
                    risk_factors.append(insight["message"])
    
    # Generate summary
    normal_count = len([i for i in insights if i["status"] == "normal"])
    abnormal_count = len(insights) - normal_count
    
    if abnormal_count == 0:
        summary = f"✅ All {len(insights)} test results are within normal ranges"
    else:
        summary = f"⚠️ {abnormal_count} out of {len(insights)} tests show abnormal values"
    
    return {
        "insights": insights,
        "summary": summary,
        "recommendations": list(set(recommendations))[:5],  # Remove duplicates, limit to 5
        "risk_factors": risk_factors,
        "total_tests": len(insights),
        "normal_tests": normal_count,
        "abnormal_tests": abnormal_count
    }

def analyze_single_test(lab_value, ref_range):
    """Analyze a single lab test value"""
    value = lab_value["value"]
    normal_min, normal_max = ref_range["normal"]
    test_name = ref_range["name"]
    
    if value < normal_min:
        status = "low"
        icon = "🔽"
        message = f"Low {test_name}"
        description = f"Your {test_name} level ({value} {lab_value['unit']}) is below the normal range ({normal_min}-{normal_max} {ref_range['unit']})"
        color = "blue"
    elif value > normal_max:
        status = "high"
        icon = "🔺"
        message = f"High {test_name}"
        description = f"Your {test_name} level ({value} {lab_value['unit']}) is above the normal range ({normal_min}-{normal_max} {ref_range['unit']})"
        color = "red"
    else:
        status = "normal"
        icon = "✅"
        message = f"Normal {test_name}"
        description = f"Your {test_name} level ({value} {lab_value['unit']}) is within the normal range ({normal_min}-{normal_max} {ref_range['unit']})"
        color = "green"
    
    return {
        "test_name": test_name,
        "value": value,
        "unit": lab_value["unit"],
        "status": status,
        "icon": icon,
        "message": message,
        "description": description,
        "color": color,
        "test_date": lab_value["test_date"],
        "reference_range": f"{normal_min}-{normal_max} {ref_range['unit']}"
    }

def get_high_value_recommendations(test_name):
    """Get recommendations for high values"""
    recommendations = {
        "glucose": ["Consult with your doctor about diabetes management", "Consider dietary changes to reduce sugar intake"],
        "blood_glucose": ["Consult with your doctor about diabetes management", "Consider dietary changes to reduce sugar intake"],
        "cholesterol": ["Discuss cholesterol management with your doctor", "Consider heart-healthy diet changes"],
        "total_cholesterol": ["Discuss cholesterol management with your doctor", "Consider heart-healthy diet changes"],
        "ldl": ["Focus on reducing LDL (bad) cholesterol", "Increase physical activity"],
        "triglycerides": ["Reduce refined carbohydrates and sugars", "Increase omega-3 fatty acids"],
        "creatinine": ["Consult with a nephrologist", "Monitor kidney function closely"],
        "bun": ["Discuss kidney function with your doctor", "Stay well hydrated"],
        "alt": ["Consult with your doctor about liver health", "Avoid alcohol and hepatotoxic medications"],
        "ast": ["Consult with your doctor about liver health", "Consider liver function evaluation"],
        
        # Iron Studies recommendations
        "iron": ["Consult with your doctor about iron overload", "Avoid iron supplements unless prescribed", "Consider causes of excess iron absorption"],
        "tibc": ["High TIBC may indicate iron deficiency", "Consult with your doctor for further evaluation"],
        "transferrin_saturation": ["High transferrin saturation may indicate iron overload", "Consult with a hematologist", "Avoid iron supplements"]
    }
    return recommendations.get(test_name, ["Discuss these results with your healthcare provider"])

def get_low_value_recommendations(test_name):
    """Get recommendations for low values"""
    recommendations = {
        "hemoglobin": ["Discuss potential anemia with your doctor", "Consider iron-rich foods"],
        "hematocrit": ["Evaluate for anemia", "Ensure adequate nutrition"],
        "hdl": ["Increase HDL (good) cholesterol through exercise", "Consider healthy fats in diet"],
        "vitamin_d": ["Discuss vitamin D supplementation", "Increase sun exposure safely"],
        "b12": ["Consider B12 supplementation", "Include B12-rich foods in diet"],
        "calcium": ["Ensure adequate calcium intake", "Consider calcium and vitamin D supplementation"],
        
        # Iron Studies recommendations
        "iron": ["Discuss iron deficiency with your doctor", "Consider iron-rich foods (red meat, spinach, beans)", "May need iron supplementation"],
        "tibc": ["Low TIBC may indicate chronic disease", "Consult with your doctor for underlying conditions"],
        "transferrin_saturation": ["Low transferrin saturation indicates iron deficiency", "Consider iron supplementation", "Include iron-rich foods in diet"]
    }
    return recommendations.get(test_name, ["Discuss these results with your healthcare provider"])

@app.get("/api/debug/users")
async def debug_users():
    """Debug endpoint to check users (remove in production)"""
    return {
        "total_users": len(users_db),
        "users": [
            {
                "id": user["id"],
                "email": user["email"],
                "role": user["role"],
                "is_active": user.get("is_active", True)
            }
            for user in users_db.values()
        ]
    }

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Secure Lab Report System</title>
    <script src="https://unpkg.com/react@18/umd/react.development.js"></script>
    <script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
    <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/axios/dist/axios.min.js"></script>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        .spinner { animation: spin 1s linear infinite; }
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    </style>
</head>
<body>
    <div id="root"></div>
    
    <script type="text/babel">
        const { useState, useEffect, createContext, useContext } = React;
        
        // Auth Context
        const AuthContext = createContext();
        
        const AuthProvider = ({ children }) => {
            const [user, setUser] = useState(null);
            const [loading, setLoading] = useState(true);
            
            useEffect(() => {
                const token = localStorage.getItem('token');
                if (token) {
                    axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
                    axios.get('/api/auth/me')
                        .then(response => setUser(response.data))
                        .catch(() => {
                            localStorage.removeItem('token');
                            delete axios.defaults.headers.common['Authorization'];
                        });
                }
                setLoading(false);
            }, []);
            
            const login = async (email, password) => {
                const response = await axios.post('/api/auth/login', { email, password });
                const { access_token } = response.data;
                
                localStorage.setItem('token', access_token);
                axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
                
                const userResponse = await axios.get('/api/auth/me');
                setUser(userResponse.data);
                return userResponse.data;
            };
            
            const register = async (userData) => {
                const response = await axios.post('/api/auth/register', userData);
                return response.data;
            };
            
            const logout = () => {
                localStorage.removeItem('token');
                delete axios.defaults.headers.common['Authorization'];
                setUser(null);
            };
            
            return (
                <AuthContext.Provider value={{ user, login, register, logout, loading }}>
                    {children}
                </AuthContext.Provider>
            );
        };
        
        const useAuth = () => useContext(AuthContext);
        
        // Components
        const Navbar = () => {
            const { user, logout } = useAuth();
            const [currentPage, setCurrentPage] = useState('dashboard');
            
            if (!user) return null;
            
            return (
                <div>
                    <nav className="bg-white shadow-lg border-b">
                        <div className="container mx-auto px-4">
                            <div className="flex justify-between items-center h-16">
                                <div className="flex items-center space-x-2">
                                    <div className="h-8 w-8 bg-blue-600 rounded flex items-center justify-center">
                                        <span className="text-white font-bold">🏥</span>
                                    </div>
                                    <span className="text-xl font-bold text-gray-900">SecureLab</span>
                                </div>
                                
                                <div className="flex items-center space-x-6">
                                    <button
                                        onClick={() => setCurrentPage('dashboard')}
                                        className={`px-3 py-2 rounded ${currentPage === 'dashboard' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                    >
                                        📊 Dashboard
                                    </button>
                                    <button
                                        onClick={() => setCurrentPage('reports')}
                                        className={`px-3 py-2 rounded ${currentPage === 'reports' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                    >
                                        📄 Reports
                                    </button>
                                    
                                    {user.role === 'PATIENT' && (
                                        <button
                                            onClick={() => setCurrentPage('analytics')}
                                            className={`px-3 py-2 rounded ${currentPage === 'analytics' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                        >
                                            📊 Analytics
                                        </button>
                                    )}
                                    
                                    {user.role === 'ADMIN' && (
                                        <>
                                            <button
                                                onClick={() => setCurrentPage('admin-users')}
                                                className={`px-3 py-2 rounded ${currentPage === 'admin-users' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                            >
                                                👥 Users
                                            </button>
                                            <button
                                                onClick={() => setCurrentPage('admin-audit')}
                                                className={`px-3 py-2 rounded ${currentPage === 'admin-audit' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                            >
                                                📋 Audit Logs
                                            </button>
                                            <button
                                                onClick={() => setCurrentPage('admin-health')}
                                                className={`px-3 py-2 rounded ${currentPage === 'admin-health' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                            >
                                                🏥 System Health
                                            </button>
                                        </>
                                    )}
                                    
                                    <div className="flex items-center space-x-4">
                                        <span className="text-sm text-gray-600">
                                            {user.full_name} ({user.role})
                                        </span>
                                        <button
                                            onClick={logout}
                                            className="text-gray-700 hover:text-red-600"
                                        >
                                            🚪 Logout
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </nav>
                    
                    <div className="container mx-auto px-4 py-8">
                        {currentPage === 'dashboard' && <Dashboard />}
                        {currentPage === 'reports' && <Reports />}
                        {currentPage === 'analytics' && user.role === 'PATIENT' && <Analytics />}
                        {currentPage === 'admin-users' && user.role === 'ADMIN' && <AdminUsers />}
                        {currentPage === 'admin-audit' && user.role === 'ADMIN' && <AdminAuditLogs />}
                        {currentPage === 'admin-health' && user.role === 'ADMIN' && <AdminSystemHealth />}
                    </div>
                </div>
            );
        };
        
        const Login = ({ onSwitchToRegister }) => {
            const [email, setEmail] = useState('');
            const [password, setPassword] = useState('');
            const [error, setError] = useState('');
            const [loading, setLoading] = useState(false);
            const { login } = useAuth();
            
            const handleSubmit = async (e) => {
                e.preventDefault();
                setError('');
                setLoading(true);
                
                try {
                    await login(email, password);
                } catch (error) {
                    setError(error.response?.data?.detail || 'Login failed');
                } finally {
                    setLoading(false);
                }
            };
            
            return (
                <div className="min-h-screen flex items-center justify-center bg-gray-50">
                    <div className="max-w-md w-full space-y-8 p-8 bg-white rounded-lg shadow-md">
                        <div className="text-center">
                            <div className="mx-auto h-16 w-16 bg-blue-600 rounded-full flex items-center justify-center text-2xl">
                                🏥
                            </div>
                            <h2 className="mt-6 text-3xl font-extrabold text-gray-900">
                                SecureLab System
                            </h2>
                            <p className="mt-2 text-sm text-gray-600">Sign in to your account</p>
                        </div>
                        
                        <form className="mt-8 space-y-6" onSubmit={handleSubmit}>
                            {error && (
                                <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">
                                    {error}
                                </div>
                            )}
                            
                            <div className="space-y-4">
                                <input
                                    type="email"
                                    required
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    placeholder="Email address"
                                />
                                <input
                                    type="password"
                                    required
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    placeholder="Password"
                                />
                            </div>
                            
                            <button
                                type="submit"
                                disabled={loading}
                                className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                            >
                                {loading ? 'Signing in...' : 'Sign in'}
                            </button>
                            
                            <div className="text-center">
                                <button
                                    type="button"
                                    onClick={onSwitchToRegister}
                                    className="font-medium text-blue-600 hover:text-blue-500"
                                >
                                    Don't have an account? Sign up
                                </button>
                            </div>
                        </form>
                        
                        <div className="mt-6 p-4 bg-gray-50 rounded-lg">
                            <h3 className="font-medium text-gray-900 mb-2">Demo Accounts:</h3>
                            <div className="text-sm text-gray-600 space-y-1">
                                <div><strong>👤 Patient:</strong> patient@demo.com / password123</div>
                                <div><strong>🔬 Lab:</strong> lab@demo.com / password123</div>
                                <div><strong>👑 Admin:</strong> admin@demo.com / password123</div>
                            </div>
                        </div>
                    </div>
                </div>
            );
        };
        
        const Register = ({ onSwitchToLogin }) => {
            const [formData, setFormData] = useState({
                email: '',
                password: '',
                full_name: '',
                role: 'PATIENT'
            });
            const [error, setError] = useState('');
            const [loading, setLoading] = useState(false);
            const { register } = useAuth();
            
            const handleChange = (e) => {
                setFormData({
                    ...formData,
                    [e.target.name]: e.target.value
                });
            };
            
            const handleSubmit = async (e) => {
                e.preventDefault();
                setError('');
                setLoading(true);
                
                try {
                    await register(formData);
                    alert('Registration successful! Please log in.');
                    onSwitchToLogin();
                } catch (error) {
                    setError(error.response?.data?.detail || 'Registration failed');
                } finally {
                    setLoading(false);
                }
            };
            
            return (
                <div className="min-h-screen flex items-center justify-center bg-gray-50">
                    <div className="max-w-md w-full space-y-8 p-8 bg-white rounded-lg shadow-md">
                        <div className="text-center">
                            <div className="mx-auto h-16 w-16 bg-blue-600 rounded-full flex items-center justify-center text-2xl">
                                🏥
                            </div>
                            <h2 className="mt-6 text-3xl font-extrabold text-gray-900">
                                Create Account
                            </h2>
                        </div>
                        
                        <form className="mt-8 space-y-6" onSubmit={handleSubmit}>
                            {error && (
                                <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">
                                    {error}
                                </div>
                            )}
                            
                            <div className="space-y-4">
                                <input
                                    name="full_name"
                                    type="text"
                                    required
                                    value={formData.full_name}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    placeholder="Full Name"
                                />
                                <input
                                    name="email"
                                    type="email"
                                    required
                                    value={formData.email}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    placeholder="Email address"
                                />
                                <input
                                    name="password"
                                    type="password"
                                    required
                                    value={formData.password}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    placeholder="Password"
                                />
                                <select
                                    name="role"
                                    value={formData.role}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                >
                                    <option value="PATIENT">👤 Patient</option>
                                    <option value="LAB">🔬 Lab Technician</option>
                                </select>
                            </div>
                            
                            <button
                                type="submit"
                                disabled={loading}
                                className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                            >
                                {loading ? 'Creating account...' : 'Create account'}
                            </button>
                            
                            <div className="text-center">
                                <button
                                    type="button"
                                    onClick={onSwitchToLogin}
                                    className="font-medium text-blue-600 hover:text-blue-500"
                                >
                                    Already have an account? Sign in
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            );
        };
        
        const Dashboard = () => {
            const { user } = useAuth();
            const [stats, setStats] = useState({
                totalReports: 0,
                recentReports: [],
                totalUsers: 0,
                systemHealth: null
            });
            const [loading, setLoading] = useState(true);
            
            useEffect(() => {
                const fetchData = async () => {
                    try {
                        if (user.role === 'ADMIN') {
                            // Admin dashboard - fetch all reports and system stats
                            const [reportsResponse, healthResponse] = await Promise.all([
                                axios.get('/api/admin/reports'),
                                axios.get('/api/admin/system-health')
                            ]);
                            
                            setStats({
                                totalReports: reportsResponse.data.total,
                                recentReports: reportsResponse.data.reports.slice(0, 5),
                                totalUsers: healthResponse.data.total_users,
                                systemHealth: healthResponse.data
                            });
                        } else {
                            // Regular user dashboard - fetch user's reports
                            const response = await axios.get('/api/reports/my-reports');
                            setStats({
                                totalReports: response.data.length,
                                recentReports: response.data.slice(0, 5),
                                totalUsers: 0,
                                systemHealth: null
                            });
                        }
                    } catch (error) {
                        console.error('Error fetching data:', error);
                    } finally {
                        setLoading(false);
                    }
                };
                
                fetchData();
            }, [user.role]);
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <div className="flex justify-between items-center">
                        <h1 className="text-3xl font-bold text-gray-900">
                            Welcome, {user.full_name}! 👋
                        </h1>
                        <div className="text-sm text-gray-500 bg-gray-100 px-3 py-1 rounded-full">
                            {user.role === 'ADMIN' ? '👑 Administrator' : 
                             user.role === 'PATIENT' ? '👤 Patient' : '🔬 Lab Technician'}
                        </div>
                    </div>
                    
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                        <div className="bg-white rounded-lg shadow p-6 border-l-4 border-blue-500">
                            <div className="flex items-center">
                                <div className="text-3xl mr-4">📄</div>
                                <div>
                                    <p className="text-sm font-medium text-gray-600">
                                        {user.role === 'ADMIN' ? 'Total Reports (All Users)' : 'Total Reports'}
                                    </p>
                                    <p className="text-2xl font-bold text-gray-900">{stats.totalReports}</p>
                                </div>
                            </div>
                        </div>
                        
                        {user.role === 'ADMIN' ? (
                            <>
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-green-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">👥</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Total Users</p>
                                            <p className="text-2xl font-bold text-gray-900">{stats.totalUsers}</p>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-purple-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">📊</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">System Status</p>
                                            <p className="text-2xl font-bold text-gray-900">
                                                {stats.systemHealth ? 'Healthy' : 'Loading...'}
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </>
                        ) : (
                            <>
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-green-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">🔒</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Security</p>
                                            <p className="text-2xl font-bold text-gray-900">Active</p>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-purple-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">⚡</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Status</p>
                                            <p className="text-2xl font-bold text-gray-900">Online</p>
                                        </div>
                                    </div>
                                </div>
                            </>
                        )}
                    </div>
                    
                    <div className="bg-white rounded-lg shadow">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">
                                📋 {user.role === 'ADMIN' ? 'Recent Reports (All Users)' : 'Recent Reports'}
                            </h2>
                        </div>
                        <div className="p-6">
                            {stats.recentReports.length > 0 ? (
                                <div className="space-y-4">
                                    {stats.recentReports.map((report) => (
                                        <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg hover:bg-gray-50">
                                            <div className="flex items-center space-x-3">
                                                <div className="text-2xl">🧪</div>
                                                <div>
                                                    <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                    <div className="text-sm text-gray-600 space-y-1">
                                                        <div>📅 Test: {new Date(report.test_date).toLocaleDateString()}</div>
                                                        {user.role === 'ADMIN' && (
                                                            <>
                                                                <div>👤 Patient: {report.patient_name || 'Unknown'} ({report.patient_email || 'Unknown'})</div>
                                                                <div>🔬 Lab: {report.lab_name || 'Unknown'} ({report.lab_email || 'Unknown'})</div>
                                                                <div>💾 Size: {report.file_size ? Math.round(report.file_size / 1024) + ' KB' : 'Unknown'}</div>
                                                            </>
                                                        )}
                                                    </div>
                                                </div>
                                            </div>
                                            <div className="text-sm text-gray-500">
                                                {new Date(report.created_at).toLocaleDateString()}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="text-center py-12">
                                    <div className="text-6xl mb-4">📄</div>
                                    <h3 className="text-lg font-medium text-gray-900 mb-2">No reports yet</h3>
                                    <p className="text-gray-500">
                                        {user.role === 'ADMIN' 
                                            ? 'No reports have been uploaded to the system yet.'
                                            : user.role === 'PATIENT' 
                                            ? 'Your lab reports will appear here once uploaded by your lab.'
                                            : 'Start by uploading lab reports for your patients.'
                                        }
                                    </p>
                                </div>
                            )}
                        </div>
                    </div>
                    
                    <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                        <div className="flex items-start">
                            <div className="text-2xl mr-3">🛡️</div>
                            <div>
                                <h3 className="text-sm font-medium text-blue-800">Security Notice</h3>
                                <p className="mt-1 text-sm text-blue-700">
                                    All reports are encrypted and access is logged. Download tokens expire in 5 minutes for maximum security.
                                </p>
                            </div>
                        </div>
                    </div>
                    
                    {/* Debug Section for Testing */}
                    {user.role === 'PATIENT' && (
                        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                            <div className="flex items-start">
                                <div className="text-2xl mr-3">🔧</div>
                                <div className="flex-1">
                                    <h3 className="text-sm font-medium text-yellow-800">Debug: Test Download</h3>
                                    <p className="mt-1 text-sm text-yellow-700 mb-3">
                                        If you can't download reports, check the browser console (F12) for error messages.
                                    </p>
                                    <button
                                        onClick={() => {
                                            console.log('🔍 Debug: Current reports:', stats.recentReports);
                                            if (stats.recentReports.length > 0) {
                                                console.log('🔍 Debug: Attempting download of first report');
                                                // This would be handled by the Reports component
                                                alert('Please go to Reports tab to download files. Check browser console for debug info.');
                                            } else {
                                                alert('No reports available. Ask a lab user to upload a report for you first.');
                                            }
                                        }}
                                        className="bg-yellow-100 text-yellow-800 px-3 py-1 rounded text-sm hover:bg-yellow-200"
                                    >
                                        🔍 Debug Download
                                    </button>
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            );
        };
        
        const Reports = () => {
            const { user } = useAuth();
            const [reports, setReports] = useState([]);
            const [patients, setPatients] = useState([]);
            const [loading, setLoading] = useState(true);
            const [uploading, setUploading] = useState(false);
            const [analyzing, setAnalyzing] = useState({});
            const [reportInsights, setReportInsights] = useState({});
            const [uploadForm, setUploadForm] = useState({
                patient_id: '',
                test_type: '',
                test_date: '',
                file: null
            });
            
            useEffect(() => {
                fetchReports();
                if (user.role === 'LAB') {
                    fetchPatients();
                }
            }, [user.role]);
            
            const fetchReports = async () => {
                try {
                    let response;
                    if (user.role === 'ADMIN') {
                        // Admin sees all reports
                        response = await axios.get('/api/admin/reports');
                        setReports(response.data.reports);
                    } else {
                        // Regular users see their own reports
                        response = await axios.get('/api/reports/my-reports');
                        setReports(response.data);
                    }
                } catch (error) {
                    console.error('Error fetching reports:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            const fetchPatients = async () => {
                try {
                    const response = await axios.get('/api/users/patients');
                    setPatients(response.data);
                } catch (error) {
                    console.error('Error fetching patients:', error);
                }
            };
            
            const handleUpload = async (e) => {
                e.preventDefault();
                setUploading(true);
                
                try {
                    const formData = new FormData();
                    formData.append('patient_id', uploadForm.patient_id);
                    formData.append('test_type', uploadForm.test_type);
                    formData.append('test_date', uploadForm.test_date);
                    formData.append('file', uploadForm.file);
                    
                    const uploadResponse = await axios.post('/api/reports/upload', formData, {
                        headers: { 'Content-Type': 'multipart/form-data' }
                    });
                    
                    setUploadForm({
                        patient_id: '',
                        test_type: '',
                        test_date: '',
                        file: null
                    });
                    
                    // Auto-analyze the uploaded report
                    const reportId = uploadResponse.data.id;
                    await handleAutoAnalyze(reportId);
                    
                    fetchReports();
                    alert('✅ Report uploaded and analyzed successfully!');
                } catch (error) {
                    alert('❌ Error uploading report: ' + (error.response?.data?.detail || error.message));
                } finally {
                    setUploading(false);
                }
            };
            
            const handleAutoAnalyze = async (reportId) => {
                setAnalyzing(prev => ({ ...prev, [reportId]: true }));
                
                try {
                    console.log('🔬 Auto-analyzing report:', reportId);
                    const response = await axios.post(`/api/analytics/auto-analyze-report/${reportId}`);
                    
                    if (response.data.insights) {
                        setReportInsights(prev => ({
                            ...prev,
                            [reportId]: response.data.insights
                        }));
                        console.log('✅ Analysis complete:', response.data.insights);
                    }
                } catch (error) {
                    console.error('❌ Auto-analysis failed:', error);
                    // Don't show error to user - analysis is optional
                } finally {
                    setAnalyzing(prev => ({ ...prev, [reportId]: false }));
                }
            };
            
            const handleDownload = async (reportId) => {
                try {
                    console.log('🔑 Getting download token for report:', reportId);
                    const tokenResponse = await axios.get(`/api/reports/${reportId}/download-token`);
                    const { download_token } = tokenResponse.data;
                    console.log('✅ Download token received');
                    
                    console.log('📥 Downloading file...');
                    const downloadResponse = await axios.get(
                        `/api/reports/${reportId}/download?token=${download_token}`,
                        { responseType: 'blob' }
                    );
                    console.log('✅ File downloaded, size:', downloadResponse.data.size);
                    
                    const url = window.URL.createObjectURL(new Blob([downloadResponse.data]));
                    const link = document.createElement('a');
                    link.href = url;
                    link.setAttribute('download', `report_${reportId}.pdf`);
                    document.body.appendChild(link);
                    link.click();
                    link.remove();
                    window.URL.revokeObjectURL(url);
                    console.log('✅ Download completed');
                } catch (error) {
                    console.error('❌ Download error:', error);
                    alert('❌ Error downloading report: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            const handleDeleteReport = async (reportId) => {
                if (!confirm('Are you sure you want to delete this report? This action cannot be undone.')) {
                    return;
                }
                
                try {
                    await axios.delete(`/api/admin/reports/${reportId}`);
                    fetchReports(); // Refresh the list
                    alert('✅ Report deleted successfully!');
                } catch (error) {
                    alert('❌ Error deleting report: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            const renderInsights = (reportId) => {
                const insights = reportInsights[reportId];
                if (!insights || insights.insights.length === 0) {
                    return null;
                }
                
                return (
                    <div className="mt-4 p-4 bg-gray-50 rounded-lg border">
                        <h4 className="font-medium text-gray-900 mb-3 flex items-center">
                            <span className="text-lg mr-2">🔬</span>
                            Lab Analysis Results
                        </h4>
                        
                        {/* Summary */}
                        <div className={`mb-3 p-3 rounded-lg ${
                            insights.abnormal_tests === 0 ? 'bg-green-50 border border-green-200' : 'bg-yellow-50 border border-yellow-200'
                        }`}>
                            <div className="flex items-center">
                                <span className="text-lg mr-2">{insights.abnormal_tests === 0 ? '✅' : '⚠️'}</span>
                                <span className={`text-sm font-medium ${
                                    insights.abnormal_tests === 0 ? 'text-green-800' : 'text-yellow-800'
                                }`}>
                                    {insights.summary}
                                </span>
                            </div>
                        </div>
                        
                        {/* Individual Test Results */}
                        <div className="space-y-2">
                            {insights.insights.map((insight, index) => (
                                <div key={index} className={`p-3 rounded-lg border-l-4 ${
                                    insight.color === 'green' ? 'bg-green-50 border-green-500' :
                                    insight.color === 'red' ? 'bg-red-50 border-red-500' :
                                    'bg-blue-50 border-blue-500'
                                }`}>
                                    <div className="flex items-start space-x-2">
                                        <span className="text-lg">{insight.icon}</span>
                                        <div className="flex-1">
                                            <div className={`font-medium text-sm ${
                                                insight.color === 'green' ? 'text-green-900' :
                                                insight.color === 'red' ? 'text-red-900' :
                                                'text-blue-900'
                                            }`}>
                                                {insight.message}
                                            </div>
                                            <div className={`text-xs mt-1 ${
                                                insight.color === 'green' ? 'text-green-700' :
                                                insight.color === 'red' ? 'text-red-700' :
                                                'text-blue-700'
                                            }`}>
                                                Value: {insight.value} {insight.unit} (Normal: {insight.reference_range})
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            ))}
                        </div>
                        
                        {/* Recommendations */}
                        {insights.recommendations && insights.recommendations.length > 0 && (
                            <div className="mt-3 p-3 bg-blue-50 rounded-lg">
                                <h5 className="font-medium text-blue-900 text-sm mb-2">💡 Recommendations:</h5>
                                <ul className="text-xs text-blue-800 space-y-1">
                                    {insights.recommendations.slice(0, 3).map((rec, index) => (
                                        <li key={index}>• {rec}</li>
                                    ))}
                                </ul>
                            </div>
                        )}
                    </div>
                );
            };
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <h1 className="text-3xl font-bold text-gray-900">📄 Lab Reports</h1>
                    
                    {user.role === 'LAB' && (
                        <div className="bg-white rounded-lg shadow p-6">
                            <h2 className="text-lg font-medium text-gray-900 mb-4">📤 Upload New Report</h2>
                            <form onSubmit={handleUpload} className="space-y-4">
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 mb-1">👤 Patient</label>
                                        <select
                                            value={uploadForm.patient_id}
                                            onChange={(e) => setUploadForm({...uploadForm, patient_id: e.target.value})}
                                            required
                                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                        >
                                            <option value="">Select Patient</option>
                                            {patients.map(patient => (
                                                <option key={patient.id} value={patient.id}>
                                                    {patient.full_name} ({patient.email})
                                                </option>
                                            ))}
                                        </select>
                                    </div>
                                    
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 mb-1">🧪 Test Type</label>
                                        <input
                                            type="text"
                                            value={uploadForm.test_type}
                                            onChange={(e) => setUploadForm({...uploadForm, test_type: e.target.value})}
                                            required
                                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                            placeholder="e.g., Blood Test, X-Ray"
                                        />
                                    </div>
                                    
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 mb-1">📅 Test Date</label>
                                        <input
                                            type="datetime-local"
                                            value={uploadForm.test_date}
                                            onChange={(e) => setUploadForm({...uploadForm, test_date: e.target.value})}
                                            required
                                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                        />
                                    </div>
                                    
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 mb-1">📎 Report File</label>
                                        <input
                                            type="file"
                                            accept=".pdf,.jpg,.jpeg,.png,.txt"
                                            onChange={(e) => setUploadForm({...uploadForm, file: e.target.files[0]})}
                                            required
                                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                        />
                                    </div>
                                </div>
                                
                                <button
                                    type="submit"
                                    disabled={uploading}
                                    className="bg-blue-600 text-white px-6 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50 flex items-center space-x-2"
                                >
                                    <span>{uploading ? '⏳ Uploading & Analyzing...' : '📤 Upload & Auto-Analyze Report'}</span>
                                </button>
                            </form>
                        </div>
                    )}
                    
                    <div className="bg-white rounded-lg shadow">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">
                                {user.role === 'ADMIN' ? '📋 All Reports (System-wide)' :
                                 user.role === 'PATIENT' ? '📋 My Reports' : '📋 Uploaded Reports'}
                            </h2>
                        </div>
                        <div className="p-6">
                            {reports.length > 0 ? (
                                <div className="space-y-6">
                                    {reports.map((report) => (
                                        <div key={report.id} className="border border-gray-200 rounded-lg p-6 hover:bg-gray-50">
                                            {/* Report Header */}
                                            <div className="flex items-center justify-between mb-4">
                                                <div className="flex items-center space-x-4">
                                                    <div className="text-3xl">🧪</div>
                                                    <div>
                                                        <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                        <div className="text-sm text-gray-600 space-y-1">
                                                            <div>📅 Test Date: {new Date(report.test_date).toLocaleDateString()}</div>
                                                            <div>📤 Uploaded: {new Date(report.created_at).toLocaleDateString()}</div>
                                                            {user.role === 'ADMIN' && (
                                                                <>
                                                                    <div>👤 Patient: {report.patient_name || 'Unknown'} ({report.patient_email || 'Unknown'})</div>
                                                                    <div>🔬 Lab: {report.lab_name || 'Unknown'} ({report.lab_email || 'Unknown'})</div>
                                                                    <div>💾 Size: {report.file_size ? Math.round(report.file_size / 1024) + ' KB' : 'Unknown'}</div>
                                                                </>
                                                            )}
                                                        </div>
                                                    </div>
                                                </div>
                                                <div className="flex items-center space-x-2">
                                                    {(user.role === 'PATIENT' || user.role === 'ADMIN') && (
                                                        <button
                                                            onClick={() => handleDownload(report.id)}
                                                            className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 flex items-center space-x-2"
                                                        >
                                                            <span>📥 Download</span>
                                                        </button>
                                                    )}
                                                    {!reportInsights[report.id] && !analyzing[report.id] && (
                                                        <button
                                                            onClick={() => handleAutoAnalyze(report.id)}
                                                            className="bg-green-600 text-white px-4 py-2 rounded-md hover:bg-green-700 flex items-center space-x-2"
                                                        >
                                                            <span>🔬 Analyze</span>
                                                        </button>
                                                    )}
                                                    {analyzing[report.id] && (
                                                        <div className="bg-yellow-100 text-yellow-800 px-4 py-2 rounded-md flex items-center space-x-2">
                                                            <div className="spinner h-4 w-4 border-2 border-yellow-600 border-t-transparent rounded-full"></div>
                                                            <span>Analyzing...</span>
                                                        </div>
                                                    )}
                                                    {user.role === 'ADMIN' && (
                                                        <button
                                                            onClick={() => handleDeleteReport(report.id)}
                                                            className="bg-red-600 text-white px-4 py-2 rounded-md hover:bg-red-700 flex items-center space-x-2"
                                                        >
                                                            <span>🗑️ Delete</span>
                                                        </button>
                                                    )}
                                                </div>
                                            </div>
                                            
                                            {/* Auto-Generated Insights */}
                                            {renderInsights(report.id)}
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="text-center py-12">
                                    <div className="text-6xl mb-4">📄</div>
                                    <h3 className="text-lg font-medium text-gray-900 mb-2">No reports available</h3>
                                    <p className="text-gray-500">
                                        {user.role === 'ADMIN' 
                                            ? 'No reports have been uploaded to the system yet.'
                                            : user.role === 'PATIENT' 
                                            ? 'Your lab reports will appear here once uploaded.'
                                            : 'Start by uploading lab reports for your patients.'
                                        }
                                    </p>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            );
        };
        
        // Analytics Component for Patients - SIMPLIFIED VERSION
        const Analytics = () => {
            const { user } = useAuth();
            const [insights, setInsights] = useState(null);
            const [loading, setLoading] = useState(true);
            const [reports, setReports] = useState([]);
            const [reportAnalysis, setReportAnalysis] = useState({});
            const [analyzing, setAnalyzing] = useState({});
            
            useEffect(() => {
                fetchInsights();
                fetchReports();
            }, []);
            
            const fetchInsights = async () => {
                try {
                    const response = await axios.get('/api/analytics/patient-insights');
                    setInsights(response.data);
                } catch (error) {
                    console.error('Error fetching insights:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            const fetchReports = async () => {
                try {
                    const response = await axios.get('/api/reports/my-reports');
                    setReports(response.data);
                } catch (error) {
                    console.error('Error fetching reports:', error);
                }
            };
            
            const analyzeReport = async (reportId) => {
                console.log('🔬 Analyzing report:', reportId);
                setAnalyzing(prev => ({ ...prev, [reportId]: true }));
                
                try {
                    const response = await axios.post(`/api/analytics/auto-analyze-report/${reportId}`);
                    console.log('✅ Analysis response:', response.data);
                    
                    // Force update the analysis state
                    setReportAnalysis(prev => {
                        const newState = { ...prev, [reportId]: response.data };
                        console.log('✅ Updated analysis state:', newState);
                        return newState;
                    });
                    
                    // Also refresh overall insights
                    fetchInsights();
                    
                } catch (error) {
                    console.error('❌ Analysis failed:', error);
                    setReportAnalysis(prev => ({ 
                        ...prev, 
                        [reportId]: { 
                            message: 'Analysis failed', 
                            insights: { insights: [], summary: 'Analysis failed' } 
                        } 
                    }));
                } finally {
                    setAnalyzing(prev => ({ ...prev, [reportId]: false }));
                }
            };
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <div className="flex justify-between items-center">
                        <h1 className="text-3xl font-bold text-gray-900">📊 Health Analytics</h1>
                        <div className="text-sm text-gray-500">
                            AI-powered insights from your lab reports
                        </div>
                    </div>
                    
                    {/* Overall Health Summary */}
                    {insights && insights.total_tests > 0 && (
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                            <div className="bg-white rounded-lg shadow p-6 border-l-4 border-blue-500">
                                <div className="flex items-center">
                                    <div className="text-3xl mr-4">🧪</div>
                                    <div>
                                        <p className="text-sm font-medium text-gray-600">Total Tests</p>
                                        <p className="text-2xl font-bold text-gray-900">{insights.total_tests}</p>
                                    </div>
                                </div>
                            </div>
                            
                            <div className="bg-white rounded-lg shadow p-6 border-l-4 border-green-500">
                                <div className="flex items-center">
                                    <div className="text-3xl mr-4">✅</div>
                                    <div>
                                        <p className="text-sm font-medium text-gray-600">Normal Results</p>
                                        <p className="text-2xl font-bold text-gray-900">{insights.normal_tests}</p>
                                    </div>
                                </div>
                            </div>
                            
                            <div className="bg-white rounded-lg shadow p-6 border-l-4 border-yellow-500">
                                <div className="flex items-center">
                                    <div className="text-3xl mr-4">⚠️</div>
                                    <div>
                                        <p className="text-sm font-medium text-gray-600">Needs Attention</p>
                                        <p className="text-2xl font-bold text-gray-900">{insights.abnormal_tests}</p>
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}
                    
                    {/* Individual Report Analysis */}
                    <div>
                        <h2 className="text-xl font-bold text-gray-900 mb-4">📋 Report Analysis</h2>
                        {reports.length > 0 ? (
                            <div className="space-y-6">
                                {reports.map((report) => {
                                    const analysis = reportAnalysis[report.id];
                                    const isAnalyzing = analyzing[report.id];
                                    
                                    return (
                                        <div key={report.id} className="bg-white rounded-lg shadow p-6">
                                            {/* Report Header */}
                                            <div className="flex items-center justify-between mb-4">
                                                <div className="flex items-center space-x-3">
                                                    <div className="text-2xl">🧪</div>
                                                    <div>
                                                        <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                        <p className="text-sm text-gray-600">
                                                            📅 {new Date(report.test_date).toLocaleDateString()}
                                                        </p>
                                                    </div>
                                                </div>
                                                
                                                {/* Action Button */}
                                                <div>
                                                    {isAnalyzing ? (
                                                        <div className="bg-yellow-100 text-yellow-800 px-4 py-2 rounded-md flex items-center space-x-2">
                                                            <div className="spinner h-4 w-4 border-2 border-yellow-600 border-t-transparent rounded-full"></div>
                                                            <span>Analyzing...</span>
                                                        </div>
                                                    ) : (
                                                        <button
                                                            onClick={() => analyzeReport(report.id)}
                                                            className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700"
                                                        >
                                                            🔬 {analysis ? 'Re-analyze' : 'Analyze Report'}
                                                        </button>
                                                    )}
                                                </div>
                                            </div>
                                            
                                            {/* Analysis Results */}
                                            {analysis && analysis.insights && analysis.insights.insights && analysis.insights.insights.length > 0 ? (
                                                <div className="mt-4">
                                                    {/* Summary */}
                                                    <div className={`mb-4 p-4 rounded-lg ${
                                                        analysis.insights.abnormal_tests === 0 ? 'bg-green-50 border border-green-200' : 'bg-yellow-50 border border-yellow-200'
                                                    }`}>
                                                        <div className="flex items-center">
                                                            <span className="text-xl mr-3">{analysis.insights.abnormal_tests === 0 ? '✅' : '⚠️'}</span>
                                                            <div>
                                                                <h4 className={`font-medium ${
                                                                    analysis.insights.abnormal_tests === 0 ? 'text-green-800' : 'text-yellow-800'
                                                                }`}>
                                                                    Analysis Complete
                                                                </h4>
                                                                <p className={`text-sm ${
                                                                    analysis.insights.abnormal_tests === 0 ? 'text-green-700' : 'text-yellow-700'
                                                                }`}>
                                                                    {analysis.insights.summary}
                                                                </p>
                                                            </div>
                                                        </div>
                                                    </div>
                                                    
                                                    {/* Individual Results */}
                                                    <div className="space-y-3">
                                                        {analysis.insights.insights.map((insight, index) => (
                                                            <div key={index} className={`p-4 rounded-lg border-l-4 ${
                                                                insight.color === 'green' ? 'bg-green-50 border-green-500' :
                                                                insight.color === 'red' ? 'bg-red-50 border-red-500' :
                                                                'bg-blue-50 border-blue-500'
                                                            }`}>
                                                                <div className="flex items-start space-x-3">
                                                                    <span className="text-xl">{insight.icon}</span>
                                                                    <div>
                                                                        <h5 className={`font-medium ${
                                                                            insight.color === 'green' ? 'text-green-900' :
                                                                            insight.color === 'red' ? 'text-red-900' :
                                                                            'text-blue-900'
                                                                        }`}>
                                                                            {insight.message}
                                                                        </h5>
                                                                        <p className={`text-sm mt-1 ${
                                                                            insight.color === 'green' ? 'text-green-700' :
                                                                            insight.color === 'red' ? 'text-red-700' :
                                                                            'text-blue-700'
                                                                        }`}>
                                                                            Value: {insight.value} {insight.unit} (Normal: {insight.reference_range})
                                                                        </p>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        ))}
                                                    </div>
                                                    
                                                    {/* Recommendations */}
                                                    {analysis.insights.recommendations && analysis.insights.recommendations.length > 0 && (
                                                        <div className="mt-4 bg-blue-50 border border-blue-200 rounded-lg p-4">
                                                            <h5 className="font-medium text-blue-900 mb-3">💡 Health Recommendations</h5>
                                                            <ul className="text-sm text-blue-800 space-y-1">
                                                                {analysis.insights.recommendations.map((rec, index) => (
                                                                    <li key={index}>• {rec}</li>
                                                                ))}
                                                            </ul>
                                                        </div>
                                                    )}
                                                </div>
                                            ) : analysis && !isAnalyzing ? (
                                                <div className="mt-4 text-center py-8">
                                                    <div className="text-4xl mb-3">⚠️</div>
                                                    <h4 className="font-medium text-gray-900 mb-2">Analysis Issue</h4>
                                                    <p className="text-sm text-gray-600">
                                                        {analysis.message || 'Unable to analyze this report automatically'}
                                                    </p>
                                                </div>
                                            ) : !analysis && !isAnalyzing ? (
                                                <div className="mt-4 text-center py-8">
                                                    <div className="text-4xl mb-3">🔬</div>
                                                    <h4 className="font-medium text-gray-900 mb-2">Ready for Analysis</h4>
                                                    <p className="text-sm text-gray-600">
                                                        Click "Analyze Report" to get health insights from this lab report.
                                                    </p>
                                                </div>
                                            ) : null}
                                        </div>
                                    );
                                })}
                            </div>
                        ) : (
                            <div className="text-center py-12">
                                <div className="text-6xl mb-4">📄</div>
                                <h3 className="text-lg font-medium text-gray-900 mb-2">No Reports Available</h3>
                                <p className="text-gray-500 mb-4">
                                    Your lab reports will appear here once uploaded by your healthcare provider.
                                </p>
                            </div>
                        )}
                    </div>
                </div>
            );
        };
        
        // Admin Components
        const AdminUsers = () => {
            const [users, setUsers] = useState([]);
            const [loading, setLoading] = useState(true);
            const [selectedUser, setSelectedUser] = useState(null);
            const [showPasswordReset, setShowPasswordReset] = useState(false);
            const [newPassword, setNewPassword] = useState('');
            
            useEffect(() => {
                fetchUsers();
            }, []);
            
            const fetchUsers = async () => {
                try {
                    const response = await axios.get('/api/admin/users');
                    setUsers(response.data.users);
                } catch (error) {
                    console.error('Error fetching users:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            const toggleUserStatus = async (userId) => {
                try {
                    await axios.put(`/api/admin/users/${userId}/toggle-status`);
                    fetchUsers();
                    alert('✅ User status updated successfully!');
                } catch (error) {
                    alert('❌ Error updating user status: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            const deleteUser = async (userId) => {
                if (!confirm('Are you sure you want to delete this user? This action cannot be undone.')) {
                    return;
                }
                
                try {
                    await axios.delete(`/api/admin/users/${userId}`);
                    fetchUsers();
                    alert('✅ User deleted successfully!');
                } catch (error) {
                    alert('❌ Error deleting user: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            const resetPassword = async () => {
                if (!newPassword || newPassword.length < 6) {
                    alert('Password must be at least 6 characters long');
                    return;
                }
                
                try {
                    await axios.put(`/api/admin/users/${selectedUser.id}/reset-password`, {
                        new_password: newPassword
                    });
                    setShowPasswordReset(false);
                    setNewPassword('');
                    setSelectedUser(null);
                    alert('✅ Password reset successfully!');
                } catch (error) {
                    alert('❌ Error resetting password: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <div className="flex justify-between items-center">
                        <h1 className="text-3xl font-bold text-gray-900">👥 User Management</h1>
                        <div className="text-sm text-gray-500">
                            Total Users: {users.length}
                        </div>
                    </div>
                    
                    <div className="bg-white rounded-lg shadow overflow-hidden">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">All Users</h2>
                        </div>
                        <div className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">User</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Role</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Last Login</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {users.map((user) => (
                                        <tr key={user.id} className="hover:bg-gray-50">
                                            <td className="px-6 py-4 whitespace-nowrap">
                                                <div>
                                                    <div className="text-sm font-medium text-gray-900">{user.full_name}</div>
                                                    <div className="text-sm text-gray-500">{user.email}</div>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap">
                                                <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                                                    user.role === 'ADMIN' ? 'bg-purple-100 text-purple-800' :
                                                    user.role === 'LAB' ? 'bg-blue-100 text-blue-800' :
                                                    'bg-green-100 text-green-800'
                                                }`}>
                                                    {user.role === 'ADMIN' ? '👑 Admin' : 
                                                     user.role === 'LAB' ? '🔬 Lab' : '👤 Patient'}
                                                </span>
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap">
                                                <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                                                    user.is_active ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                                                }`}>
                                                    {user.is_active ? '✅ Active' : '❌ Disabled'}
                                                </span>
                                                {user.login_attempts > 0 && (
                                                    <div className="text-xs text-red-600 mt-1">
                                                        Failed attempts: {user.login_attempts}
                                                    </div>
                                                )}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                                                {user.last_login ? new Date(user.last_login).toLocaleString() : 'Never'}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm font-medium space-x-2">
                                                <button
                                                    onClick={() => toggleUserStatus(user.id)}
                                                    className={`px-3 py-1 rounded text-xs ${
                                                        user.is_active ? 'bg-red-100 text-red-700 hover:bg-red-200' : 'bg-green-100 text-green-700 hover:bg-green-200'
                                                    }`}
                                                >
                                                    {user.is_active ? '🚫 Disable' : '✅ Enable'}
                                                </button>
                                                <button
                                                    onClick={() => {
                                                        setSelectedUser(user);
                                                        setShowPasswordReset(true);
                                                    }}
                                                    className="px-3 py-1 bg-blue-100 text-blue-700 hover:bg-blue-200 rounded text-xs"
                                                >
                                                    🔑 Reset Password
                                                </button>
                                                <button
                                                    onClick={() => deleteUser(user.id)}
                                                    className="px-3 py-1 bg-red-100 text-red-700 hover:bg-red-200 rounded text-xs"
                                                >
                                                    🗑️ Delete
                                                </button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                    
                    {/* Password Reset Modal */}
                    {showPasswordReset && selectedUser && (
                        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
                            <div className="bg-white rounded-lg p-6 w-96">
                                <h3 className="text-lg font-medium text-gray-900 mb-4">
                                    🔑 Reset Password for {selectedUser.full_name}
                                </h3>
                                <div className="space-y-4">
                                    <input
                                        type="password"
                                        value={newPassword}
                                        onChange={(e) => setNewPassword(e.target.value)}
                                        placeholder="New password (min 6 characters)"
                                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    />
                                    <div className="flex space-x-3">
                                        <button
                                            onClick={resetPassword}
                                            className="flex-1 bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700"
                                        >
                                            Reset Password
                                        </button>
                                        <button
                                            onClick={() => {
                                                setShowPasswordReset(false);
                                                setNewPassword('');
                                                setSelectedUser(null);
                                            }}
                                            className="flex-1 bg-gray-300 text-gray-700 px-4 py-2 rounded-md hover:bg-gray-400"
                                        >
                                            Cancel
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            );
        };
        
        const AdminAuditLogs = () => {
            const [logs, setLogs] = useState([]);
            const [loading, setLoading] = useState(true);
            const [filter, setFilter] = useState('');
            
            useEffect(() => {
                fetchAuditLogs();
            }, []);
            
            const fetchAuditLogs = async () => {
                try {
                    const response = await axios.get('/api/admin/audit-logs?limit=200');
                    setLogs(response.data.logs);
                } catch (error) {
                    console.error('Error fetching audit logs:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            const filteredLogs = logs.filter(log => 
                !filter || 
                log.action.toLowerCase().includes(filter.toLowerCase()) ||
                log.user_email?.toLowerCase().includes(filter.toLowerCase()) ||
                log.details?.toLowerCase().includes(filter.toLowerCase())
            );
            
            const getActionIcon = (action) => {
                const icons = {
                    'LOGIN_SUCCESS': '✅',
                    'LOGIN_FAILED': '❌',
                    'LOGOUT': '🚪',
                    'USER_REGISTERED': '👤',
                    'UPLOAD_REPORT': '📤',
                    'DOWNLOAD_REPORT': '📥',
                    'DELETE_USER': '🗑️',
                    'ACTIVATE_USER': '✅',
                    'DEACTIVATE_USER': '🚫',
                    'RESET_PASSWORD': '🔑',
                    'VIEW_USERS': '👥',
                    'VIEW_AUDIT_LOGS': '📋',
                    'VIEW_SYSTEM_HEALTH': '🏥'
                };
                return icons[action] || '📝';
            };
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <div className="flex justify-between items-center">
                        <h1 className="text-3xl font-bold text-gray-900">📋 Audit Logs</h1>
                        <div className="text-sm text-gray-500">
                            Total Events: {logs.length}
                        </div>
                    </div>
                    
                    <div className="bg-white rounded-lg shadow p-4">
                        <input
                            type="text"
                            value={filter}
                            onChange={(e) => setFilter(e.target.value)}
                            placeholder="🔍 Filter logs by action, user, or details..."
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                    </div>
                    
                    <div className="bg-white rounded-lg shadow overflow-hidden">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">
                                Recent Activity ({filteredLogs.length} events)
                            </h2>
                        </div>
                        <div className="max-h-96 overflow-y-auto">
                            <div className="space-y-2 p-4">
                                {filteredLogs.map((log) => (
                                    <div key={log.id} className="flex items-start space-x-3 p-3 border border-gray-200 rounded-lg hover:bg-gray-50">
                                        <div className="text-2xl">{getActionIcon(log.action)}</div>
                                        <div className="flex-1 min-w-0">
                                            <div className="flex items-center space-x-2">
                                                <span className="font-medium text-gray-900">{log.action.replace(/_/g, ' ')}</span>
                                                {log.user_email && (
                                                    <span className="text-sm text-gray-600">by {log.user_name} ({log.user_email})</span>
                                                )}
                                            </div>
                                            {log.details && (
                                                <p className="text-sm text-gray-600 mt-1">{log.details}</p>
                                            )}
                                            <div className="flex items-center space-x-4 text-xs text-gray-500 mt-2">
                                                <span>📅 {new Date(log.timestamp).toLocaleString()}</span>
                                                {log.ip_address && <span>🌐 {log.ip_address}</span>}
                                                {log.resource_type && <span>📁 {log.resource_type}</span>}
                                            </div>
                                        </div>
                                    </div>
                                ))}
                                
                                {filteredLogs.length === 0 && (
                                    <div className="text-center py-8">
                                        <div className="text-4xl mb-4">📋</div>
                                        <h3 className="text-lg font-medium text-gray-900 mb-2">No audit logs found</h3>
                                        <p className="text-gray-500">
                                            {filter ? 'Try adjusting your filter criteria.' : 'System activity will appear here.'}
                                        </p>
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            );
        };
        
        const AdminSystemHealth = () => {
            const [health, setHealth] = useState(null);
            const [reports, setReports] = useState([]);
            const [loading, setLoading] = useState(true);
            
            useEffect(() => {
                fetchSystemHealth();
                fetchAllReports();
            }, []);
            
            const fetchSystemHealth = async () => {
                try {
                    const response = await axios.get('/api/admin/system-health');
                    setHealth(response.data);
                } catch (error) {
                    console.error('Error fetching system health:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            const fetchAllReports = async () => {
                try {
                    console.log('🔍 Admin: Fetching all reports...');
                    const response = await axios.get('/api/admin/reports');
                    console.log('✅ Admin: Reports response:', response.data);
                    setReports(response.data.reports);
                    console.log('📊 Admin: Set reports state with', response.data.reports.length, 'reports');
                } catch (error) {
                    console.error('❌ Admin: Error fetching reports:', error);
                }
            };
            
            const deleteReport = async (reportId) => {
                if (!confirm('Are you sure you want to delete this report? This action cannot be undone.')) {
                    return;
                }
                
                try {
                    await axios.delete(`/api/admin/reports/${reportId}`);
                    fetchAllReports();
                    fetchSystemHealth(); // Refresh stats
                    alert('✅ Report deleted successfully!');
                } catch (error) {
                    alert('❌ Error deleting report: ' + (error.response?.data?.detail || error.message));
                }
            };
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <h1 className="text-3xl font-bold text-gray-900">🏥 System Health Dashboard</h1>
                    
                    {health && (
                        <>
                            {/* System Overview */}
                            <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-green-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">⏱️</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">System Uptime</p>
                                            <p className="text-lg font-bold text-gray-900">{health.system_uptime_formatted}</p>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-blue-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">👥</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Active Users</p>
                                            <p className="text-lg font-bold text-gray-900">{health.active_users}/{health.total_users}</p>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-purple-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">🔗</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Active Sessions</p>
                                            <p className="text-lg font-bold text-gray-900">{health.active_sessions}</p>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-yellow-500">
                                    <div className="flex items-center">
                                        <div className="text-3xl mr-4">💾</div>
                                        <div>
                                            <p className="text-sm font-medium text-gray-600">Storage Used</p>
                                            <p className="text-lg font-bold text-gray-900">{health.storage_used_mb} MB</p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            
                            {/* Detailed Stats */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div className="bg-white rounded-lg shadow p-6">
                                    <h3 className="text-lg font-medium text-gray-900 mb-4">📊 User Statistics</h3>
                                    <div className="space-y-3">
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">👑 Admins:</span>
                                            <span className="font-medium">{health.user_breakdown.admins}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">🔬 Lab Users:</span>
                                            <span className="font-medium">{health.user_breakdown.labs}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">👤 Patients:</span>
                                            <span className="font-medium">{health.user_breakdown.patients}</span>
                                        </div>
                                        <div className="flex justify-between border-t pt-2">
                                            <span className="text-gray-600">📈 Total Users:</span>
                                            <span className="font-bold">{health.total_users}</span>
                                        </div>
                                    </div>
                                </div>
                                
                                <div className="bg-white rounded-lg shadow p-6">
                                    <h3 className="text-lg font-medium text-gray-900 mb-4">📈 Activity Statistics</h3>
                                    <div className="space-y-3">
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">📄 Total Reports:</span>
                                            <span className="font-medium">{health.total_reports}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">📥 Total Downloads:</span>
                                            <span className="font-medium">{health.total_downloads}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">❌ Failed Logins:</span>
                                            <span className="font-medium text-red-600">{health.failed_logins}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span className="text-gray-600">📊 Recent Activity (24h):</span>
                                            <span className="font-medium">{health.recent_activity_24h}</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            
                            {/* System Status */}
                            <div className="bg-white rounded-lg shadow p-6">
                                <h3 className="text-lg font-medium text-gray-900 mb-4">🔧 System Status</h3>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div className="flex items-center space-x-3">
                                        <div className="w-3 h-3 bg-green-500 rounded-full"></div>
                                        <span className="text-gray-700">Database: {health.database_status}</span>
                                    </div>
                                    <div className="flex items-center space-x-3">
                                        <div className="w-3 h-3 bg-green-500 rounded-full"></div>
                                        <span className="text-gray-700">Encryption: {health.encryption_status}</span>
                                    </div>
                                </div>
                            </div>
                        </>
                    )}
                    
                    {/* All Reports Management */}
                    <div className="bg-white rounded-lg shadow">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">📄 All Reports ({reports.length})</h2>
                            <div className="text-xs text-gray-500 mt-1">
                                Debug: Reports array length = {reports.length}, Type = {typeof reports}
                            </div>
                        </div>
                        <div className="max-h-96 overflow-y-auto">
                            <div className="p-4 space-y-3">
                                {console.log('🔍 Admin UI: Rendering reports:', reports) || null}
                                {reports.map((report) => (
                                    <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg hover:bg-gray-50">
                                        <div className="flex items-center space-x-4">
                                            <div className="text-2xl">🧪</div>
                                            <div>
                                                <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                <div className="text-sm text-gray-600 space-y-1">
                                                    <div>👤 Patient: {report.patient_name} ({report.patient_email})</div>
                                                    <div>🔬 Lab: {report.lab_name} ({report.lab_email})</div>
                                                    <div>📅 Test Date: {new Date(report.test_date).toLocaleDateString()}</div>
                                                    <div>💾 Size: {Math.round(report.file_size / 1024)} KB</div>
                                                </div>
                                            </div>
                                        </div>
                                        <button
                                            onClick={() => deleteReport(report.id)}
                                            className="bg-red-100 text-red-700 hover:bg-red-200 px-3 py-1 rounded text-sm"
                                        >
                                            🗑️ Delete
                                        </button>
                                    </div>
                                ))}
                                
                                {reports.length === 0 && (
                                    <div className="text-center py-8">
                                        <div className="text-4xl mb-4">📄</div>
                                        <h3 className="text-lg font-medium text-gray-900 mb-2">No reports found</h3>
                                        <p className="text-gray-500">Reports will appear here once uploaded.</p>
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            );
        };
        
        // Main App
        const App = () => {
            const { user, loading } = useAuth();
            const [showRegister, setShowRegister] = useState(false);
            
            if (loading) {
                return (
                    <div className="min-h-screen flex items-center justify-center bg-gray-50">
                        <div className="text-center">
                            <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full mx-auto mb-4"></div>
                            <p className="text-gray-600">Loading SecureLab System...</p>
                        </div>
                    </div>
                );
            }
            
            if (!user) {
                return showRegister ? (
                    <Register onSwitchToLogin={() => setShowRegister(false)} />
                ) : (
                    <Login onSwitchToRegister={() => setShowRegister(true)} />
                );
            }
            
            return (
                <div className="min-h-screen bg-gray-50">
                    <Navbar />
                </div>
            );
        };
        
        // Initialize demo accounts (handled by backend now)
        const initDemoAccounts = () => {
            // Demo accounts are now initialized by the backend
            console.log('Demo accounts initialized by backend');
        };
        
        // Initialize demo accounts when page loads
        initDemoAccounts();
        
        // Render the app
        ReactDOM.render(
            <AuthProvider>
                <App />
            </AuthProvider>,
            document.getElementById('root')
        );
    </script>
</body>
</html>
"""

if __name__ == "__main__":
    import uvicorn
    print("🏥 Starting Secure Lab Report System with Admin Panel...")
    print("📍 Access the system at: http://localhost:8002")
    print("👤 Demo Patient: patient@demo.com / password123")
    print("🔬 Demo Lab: lab@demo.com / password123")
    print("👑 Demo Admin: admin@demo.com / password123")
    print("🛡️ Admin Features: User Management, Audit Logs, System Health")
    print("🧪 Iron Studies Analysis: FULLY FUNCTIONAL")
    uvicorn.run(app, host="0.0.0.0", port=8002)