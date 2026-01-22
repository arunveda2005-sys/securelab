from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.sql import func
from pydantic import BaseModel, EmailStr
from datetime import datetime, timedelta
from typing import Optional, List
from jose import JWTError, jwt
from passlib.context import CryptContext
from cryptography.fernet import Fernet
import hashlib
import os
import io
import uuid
import json

# Database setup
DATABASE_URL = "sqlite:///./labsystem.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Security setup
SECRET_KEY = "lab-system-secret-key-2024-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
ENCRYPTION_KEY = Fernet.generate_key()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Create uploads directory
os.makedirs("uploads", exist_ok=True)

# Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # PATIENT or LAB
    full_name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Report(Base):
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    lab_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    test_type = Column(String, nullable=False)
    test_date = Column(DateTime(timezone=True), nullable=False)
    file_path = Column(String, nullable=False)
    file_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class LabValue(Base):
    __tablename__ = "lab_values"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    test_name = Column(String, nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String, nullable=False)
    test_date = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# Create tables
Base.metadata.create_all(bind=engine)

# Schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str

class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class ReportResponse(BaseModel):
    id: int
    patient_id: int
    lab_id: int
    test_type: str
    test_date: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True

class LabValueCreate(BaseModel):
    patient_id: int
    test_name: str
    value: float
    unit: str
    test_date: datetime

class LabValueResponse(BaseModel):
    id: int
    patient_id: int
    test_name: str
    value: float
    unit: str
    test_date: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True

# Utility functions
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_download_token(report_id: int, user_id: int, expires_minutes: int = 5):
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes)
    to_encode = {
        "report_id": report_id,
        "user_id": user_id,
        "exp": expire,
        "type": "download"
    }
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(request: Request, db: Session = Depends(get_db)):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
    
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    return user

def encrypt_file(file_content: bytes):
    file_hash = hashlib.sha256(file_content).hexdigest()
    fernet = Fernet(ENCRYPTION_KEY)
    encrypted_content = fernet.encrypt(file_content)
    return encrypted_content, file_hash

def decrypt_file(encrypted_content: bytes):
    fernet = Fernet(ENCRYPTION_KEY)
    return fernet.decrypt(encrypted_content)

def verify_file_integrity(file_content: bytes, expected_hash: str):
    actual_hash = hashlib.sha256(file_content).hexdigest()
    return actual_hash == expected_hash

# FastAPI app
app = FastAPI(title="Secure Lab Report Sharing System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routes
@app.post("/api/auth/register", response_model=UserResponse)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    hashed_password = get_password_hash(user.password)
    db_user = User(
        email=user.email,
        hashed_password=hashed_password,
        full_name=user.full_name,
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/api/auth/login", response_model=Token)
def login_user(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

@app.post("/api/reports/upload", response_model=ReportResponse)
async def upload_report(
    patient_id: int = Form(...),
    test_type: str = Form(...),
    test_date: datetime = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "LAB":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only lab users can upload reports"
        )
    
    patient = db.query(User).filter(User.id == patient_id, User.role == "PATIENT").first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )
    
    file_content = await file.read()
    encrypted_content, file_hash = encrypt_file(file_content)
    
    secure_filename = f"{uuid.uuid4()}.pdf"
    file_path = os.path.join("uploads", secure_filename)
    
    with open(file_path, "wb") as f:
        f.write(encrypted_content)
    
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
    return db_report

@app.get("/api/reports/my-reports", response_model=List[ReportResponse])
def get_my_reports(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role == "PATIENT":
        reports = db.query(Report).filter(Report.patient_id == current_user.id).all()
    else:
        reports = db.query(Report).filter(Report.lab_id == current_user.id).all()
    return reports

@app.get("/api/reports/{report_id}/download-token")
def get_download_token(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found"
        )
    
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
    
    download_token = create_download_token(report_id, current_user.id)
    return {"download_token": download_token, "expires_in": 300}

@app.get("/api/reports/{report_id}/download")
async def download_report(report_id: int, token: str, db: Session = Depends(get_db)):
    try:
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
    
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found"
        )
    
    try:
        with open(report.file_path, "rb") as f:
            encrypted_content = f.read()
        
        decrypted_content = decrypt_file(encrypted_content)
        
        if not verify_file_integrity(decrypted_content, report.file_hash):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="File integrity check failed"
            )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error reading file"
        )
    
    return StreamingResponse(
        io.BytesIO(decrypted_content),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=report_{report_id}.pdf"}
    )

@app.post("/api/analytics/lab-values", response_model=LabValueResponse)
def add_lab_value(
    lab_value: LabValueCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "LAB":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only lab users can add lab values"
        )
    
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

@app.get("/api/analytics/lab-values", response_model=List[LabValueResponse])
def get_lab_values(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "PATIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can access their lab values"
        )
    
    lab_values = db.query(LabValue).filter(LabValue.patient_id == current_user.id).all()
    return lab_values

@app.get("/api/users/patients")
def get_patients(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "LAB":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only lab users can access patient list"
        )
    
    patients = db.query(User).filter(User.role == "PATIENT").all()
    return [{"id": p.id, "full_name": p.full_name, "email": p.email} for p in patients]

# Serve static files and frontend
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
                const formData = new FormData();
                formData.append('username', email);
                formData.append('password', password);
                
                const response = await axios.post('/api/auth/login', formData);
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
                <nav className="bg-white shadow-lg border-b">
                    <div className="container mx-auto px-4">
                        <div className="flex justify-between items-center h-16">
                            <div className="flex items-center space-x-2">
                                <div className="h-8 w-8 bg-blue-600 rounded flex items-center justify-center">
                                    <span className="text-white font-bold">S</span>
                                </div>
                                <span className="text-xl font-bold text-gray-900">SecureLab</span>
                            </div>
                            
                            <div className="flex items-center space-x-6">
                                <button
                                    onClick={() => setCurrentPage('dashboard')}
                                    className={`px-3 py-2 rounded ${currentPage === 'dashboard' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                >
                                    Dashboard
                                </button>
                                <button
                                    onClick={() => setCurrentPage('reports')}
                                    className={`px-3 py-2 rounded ${currentPage === 'reports' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                >
                                    Reports
                                </button>
                                {user.role === 'PATIENT' && (
                                    <button
                                        onClick={() => setCurrentPage('analytics')}
                                        className={`px-3 py-2 rounded ${currentPage === 'analytics' ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:text-blue-600'}`}
                                    >
                                        Analytics
                                    </button>
                                )}
                                
                                <div className="flex items-center space-x-4">
                                    <span className="text-sm text-gray-600">
                                        {user.full_name} ({user.role})
                                    </span>
                                    <button
                                        onClick={logout}
                                        className="text-gray-700 hover:text-red-600"
                                    >
                                        Logout
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div className="container mx-auto px-4 py-8">
                        {currentPage === 'dashboard' && <Dashboard />}
                        {currentPage === 'reports' && <Reports />}
                        {currentPage === 'analytics' && user.role === 'PATIENT' && <Analytics />}
                    </div>
                </nav>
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
                    <div className="max-w-md w-full space-y-8 p-8">
                        <div className="text-center">
                            <div className="mx-auto h-12 w-12 bg-blue-600 rounded-full flex items-center justify-center">
                                <span className="text-white font-bold text-xl">S</span>
                            </div>
                            <h2 className="mt-6 text-3xl font-extrabold text-gray-900">
                                Sign in to SecureLab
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
                    <div className="max-w-md w-full space-y-8 p-8">
                        <div className="text-center">
                            <div className="mx-auto h-12 w-12 bg-blue-600 rounded-full flex items-center justify-center">
                                <span className="text-white font-bold text-xl">S</span>
                            </div>
                            <h2 className="mt-6 text-3xl font-extrabold text-gray-900">
                                Create your account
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
                                    <option value="PATIENT">Patient</option>
                                    <option value="LAB">Lab Technician</option>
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
                recentReports: []
            });
            const [loading, setLoading] = useState(true);
            
            useEffect(() => {
                const fetchData = async () => {
                    try {
                        const response = await axios.get('/api/reports/my-reports');
                        setStats({
                            totalReports: response.data.length,
                            recentReports: response.data.slice(0, 5)
                        });
                    } catch (error) {
                        console.error('Error fetching data:', error);
                    } finally {
                        setLoading(false);
                    }
                };
                
                fetchData();
            }, []);
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <h1 className="text-3xl font-bold text-gray-900">
                        Welcome back, {user.full_name}
                    </h1>
                    
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-blue-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">📄</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Total Reports</p>
                                    <p className="text-2xl font-bold text-gray-900">{stats.totalReports}</p>
                                </div>
                            </div>
                        </div>
                        
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-green-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">📊</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Role</p>
                                    <p className="text-2xl font-bold text-gray-900">{user.role}</p>
                                </div>
                            </div>
                        </div>
                        
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-purple-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">🔒</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Security</p>
                                    <p className="text-2xl font-bold text-gray-900">Active</p>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div className="bg-white rounded-lg shadow">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">Recent Reports</h2>
                        </div>
                        <div className="p-6">
                            {stats.recentReports.length > 0 ? (
                                <div className="space-y-4">
                                    {stats.recentReports.map((report) => (
                                        <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                                            <div>
                                                <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                <p className="text-sm text-gray-600">
                                                    Test Date: {new Date(report.test_date).toLocaleDateString()}
                                                </p>
                                            </div>
                                            <div className="text-sm text-gray-500">
                                                {new Date(report.created_at).toLocaleDateString()}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="text-center py-8">
                                    <div className="text-4xl mb-4">📄</div>
                                    <h3 className="text-sm font-medium text-gray-900">No reports yet</h3>
                                    <p className="text-sm text-gray-500">
                                        {user.role === 'PATIENT' 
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
        
        const Reports = () => {
            const { user } = useAuth();
            const [reports, setReports] = useState([]);
            const [patients, setPatients] = useState([]);
            const [loading, setLoading] = useState(true);
            const [uploading, setUploading] = useState(false);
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
                    const response = await axios.get('/api/reports/my-reports');
                    setReports(response.data);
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
                    
                    await axios.post('/api/reports/upload', formData, {
                        headers: { 'Content-Type': 'multipart/form-data' }
                    });
                    
                    setUploadForm({
                        patient_id: '',
                        test_type: '',
                        test_date: '',
                        file: null
                    });
                    fetchReports();
                    alert('Report uploaded successfully!');
                } catch (error) {
                    alert('Error uploading report: ' + (error.response?.data?.detail || error.message));
                } finally {
                    setUploading(false);
                }
            };
            
            const handleDownload = async (reportId) => {
                try {
                    const tokenResponse = await axios.get(`/api/reports/${reportId}/download-token`);
                    const { download_token } = tokenResponse.data;
                    
                    const downloadResponse = await axios.get(
                        `/api/reports/${reportId}/download?token=${download_token}`,
                        { responseType: 'blob' }
                    );
                    
                    const url = window.URL.createObjectURL(new Blob([downloadResponse.data]));
                    const link = document.createElement('a');
                    link.href = url;
                    link.setAttribute('download', `report_${reportId}.pdf`);
                    document.body.appendChild(link);
                    link.click();
                    link.remove();
                    window.URL.revokeObjectURL(url);
                } catch (error) {
                    alert('Error downloading report: ' + (error.response?.data?.detail || error.message));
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
                    <h1 className="text-3xl font-bold text-gray-900">Lab Reports</h1>
                    
                    {user.role === 'LAB' && (
                        <div className="bg-white rounded-lg shadow p-6">
                            <h2 className="text-lg font-medium text-gray-900 mb-4">Upload New Report</h2>
                            <form onSubmit={handleUpload} className="space-y-4">
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <select
                                        value={uploadForm.patient_id}
                                        onChange={(e) => setUploadForm({...uploadForm, patient_id: e.target.value})}
                                        required
                                        className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    >
                                        <option value="">Select Patient</option>
                                        {patients.map(patient => (
                                            <option key={patient.id} value={patient.id}>
                                                {patient.full_name} ({patient.email})
                                            </option>
                                        ))}
                                    </select>
                                    
                                    <input
                                        type="text"
                                        value={uploadForm.test_type}
                                        onChange={(e) => setUploadForm({...uploadForm, test_type: e.target.value})}
                                        required
                                        className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                        placeholder="Test Type (e.g., Blood Test)"
                                    />
                                    
                                    <input
                                        type="datetime-local"
                                        value={uploadForm.test_date}
                                        onChange={(e) => setUploadForm({...uploadForm, test_date: e.target.value})}
                                        required
                                        className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    />
                                    
                                    <input
                                        type="file"
                                        accept=".pdf,.jpg,.jpeg,.png"
                                        onChange={(e) => setUploadForm({...uploadForm, file: e.target.files[0]})}
                                        required
                                        className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                                    />
                                </div>
                                
                                <button
                                    type="submit"
                                    disabled={uploading}
                                    className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
                                >
                                    {uploading ? 'Uploading...' : 'Upload Report'}
                                </button>
                            </form>
                        </div>
                    )}
                    
                    <div className="bg-white rounded-lg shadow">
                        <div className="px-6 py-4 border-b border-gray-200">
                            <h2 className="text-lg font-medium text-gray-900">
                                {user.role === 'PATIENT' ? 'My Reports' : 'Uploaded Reports'}
                            </h2>
                        </div>
                        <div className="p-6">
                            {reports.length > 0 ? (
                                <div className="space-y-4">
                                    {reports.map((report) => (
                                        <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                                            <div>
                                                <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                                <p className="text-sm text-gray-600">
                                                    Test Date: {new Date(report.test_date).toLocaleDateString()}
                                                </p>
                                                <p className="text-sm text-gray-600">
                                                    Uploaded: {new Date(report.created_at).toLocaleDateString()}
                                                </p>
                                            </div>
                                            <button
                                                onClick={() => handleDownload(report.id)}
                                                className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700"
                                            >
                                                Download
                                            </button>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="text-center py-8">
                                    <div className="text-4xl mb-4">📄</div>
                                    <h3 className="text-sm font-medium text-gray-900">No reports available</h3>
                                    <p className="text-sm text-gray-500">
                                        {user.role === 'PATIENT' 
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
        
        const Analytics = () => {
            const { user } = useAuth();
            const [labValues, setLabValues] = useState([]);
            const [loading, setLoading] = useState(true);
            
            useEffect(() => {
                if (user.role === 'PATIENT') {
                    fetchAnalytics();
                }
            }, [user.role]);
            
            const fetchAnalytics = async () => {
                try {
                    const response = await axios.get('/api/analytics/lab-values');
                    setLabValues(response.data);
                } catch (error) {
                    console.error('Error fetching analytics:', error);
                } finally {
                    setLoading(false);
                }
            };
            
            if (user.role !== 'PATIENT') {
                return (
                    <div className="text-center py-8">
                        <div className="text-4xl mb-4">📊</div>
                        <h3 className="text-sm font-medium text-gray-900">Analytics Not Available</h3>
                        <p className="text-sm text-gray-500">
                            Analytics are only available for patient accounts.
                        </p>
                    </div>
                );
            }
            
            if (loading) {
                return (
                    <div className="flex justify-center items-center h-64">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                );
            }
            
            return (
                <div className="space-y-6">
                    <h1 className="text-3xl font-bold text-gray-900">Health Analytics</h1>
                    
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-blue-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">📊</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Lab Values</p>
                                    <p className="text-2xl font-bold text-gray-900">{labValues.length}</p>
                                </div>
                            </div>
                        </div>
                        
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-green-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">📈</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Trends</p>
                                    <p className="text-2xl font-bold text-gray-900">Available</p>
                                </div>
                            </div>
                        </div>
                        
                        <div className="bg-white rounded-lg shadow p-6">
                            <div className="flex items-center">
                                <div className="h-8 w-8 bg-purple-600 rounded flex items-center justify-center">
                                    <span className="text-white text-sm">🔒</span>
                                </div>
                                <div className="ml-4">
                                    <p className="text-sm font-medium text-gray-600">Privacy</p>
                                    <p className="text-2xl font-bold text-gray-900">Protected</p>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div className="bg-white rounded-lg shadow p-6">
                        <h2 className="text-lg font-medium text-gray-900 mb-4">Lab Values</h2>
                        {labValues.length > 0 ? (
                            <div className="space-y-4">
                                {labValues.map((value) => (
                                    <div key={value.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                                        <div>
                                            <h3 className="font-medium text-gray-900">{value.test_name}</h3>
                                            <p className="text-sm text-gray-600">
                                                Value: {value.value} {value.unit}
                                            </p>
                                            <p className="text-sm text-gray-600">
                                                Date: {new Date(value.test_date).toLocaleDateString()}
                                            </p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        ) : (
                            <div className="text-center py-8">
                                <div className="text-4xl mb-4">📊</div>
                                <h3 className="text-sm font-medium text-gray-900">No Lab Data Available</h3>
                                <p className="text-sm text-gray-500">
                                    Analytics will appear here once your lab values are recorded.
                                </p>
                            </div>
                        )}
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
                    <div className="min-h-screen flex items-center justify-center">
                        <div className="spinner h-12 w-12 border-4 border-blue-600 border-t-transparent rounded-full"></div>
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
    uvicorn.run(app, host="0.0.0.0", port=8000)