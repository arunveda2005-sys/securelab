# Secure Lab Report Sharing System - Setup Guide

## Quick Start with Docker

1. **Clone and navigate to the project:**
   ```bash
   cd secure-lab-system
   ```

2. **Start the system:**
   ```bash
   docker-compose up -d
   ```

3. **Access the application:**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## Manual Setup

### Backend Setup

1. **Install Python dependencies:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Set up PostgreSQL database:**
   ```bash
   # Install PostgreSQL and create database
   createdb labsystem
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials and secrets
   ```

4. **Generate encryption key:**
   ```python
   from cryptography.fernet import Fernet
   print(Fernet.generate_key().decode())
   ```

5. **Run the backend:**
   ```bash
   uvicorn main:app --reload
   ```

### Frontend Setup

1. **Install Node.js dependencies:**
   ```bash
   cd frontend
   npm install
   ```

2. **Start development server:**
   ```bash
   npm run dev
   ```

## Security Configuration

### Production Deployment

1. **Environment Variables:**
   - `SECRET_KEY`: Strong JWT secret key
   - `ENCRYPTION_KEY`: 32-byte Fernet encryption key
   - `DATABASE_URL`: PostgreSQL connection string

2. **HTTPS Setup:**
   - Configure reverse proxy (nginx/Apache)
   - Obtain SSL certificates
   - Enforce HTTPS redirects

3. **Database Security:**
   - Use strong database passwords
   - Enable connection encryption
   - Regular backups with encryption

## User Roles

### Patient Users
- View their own lab reports
- Download reports with time-limited tokens
- Access personal analytics and trends
- Receive notifications for new reports

### Lab Users
- Upload encrypted lab reports for patients
- Add lab values for analytics
- View uploaded reports
- Cannot access patient analytics

## API Endpoints

### Authentication
- `POST /auth/register` - User registration
- `POST /auth/login` - User login
- `GET /auth/me` - Get current user

### Reports
- `POST /reports/upload` - Upload report (LAB only)
- `GET /reports/my-reports` - Get user's reports
- `GET /reports/{id}/download-token` - Get download token
- `GET /reports/{id}/download` - Download with token

### Analytics
- `POST /analytics/lab-values` - Add lab values (LAB only)
- `GET /analytics/trends/{test_name}` - Get trend analysis
- `GET /analytics/summary` - Get patient summary
- `GET /analytics/similar-patterns` - Get similar patterns

## Security Features

1. **File Encryption:** AES-256 encryption for all uploaded files
2. **Access Control:** Role-based permissions (PATIENT/LAB)
3. **Time-limited Tokens:** Download tokens expire in 5 minutes
4. **Audit Logging:** All actions are logged for compliance
5. **Privacy-preserving Analytics:** No raw patient data exposure
6. **File Integrity:** SHA-256 hash verification

## Testing

### Create Test Users

```bash
# Register a patient
curl -X POST "http://localhost:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "patient@example.com",
    "password": "testpass123",
    "full_name": "John Patient",
    "role": "PATIENT"
  }'

# Register a lab user
curl -X POST "http://localhost:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "lab@example.com",
    "password": "testpass123",
    "full_name": "Lab Technician",
    "role": "LAB"
  }'
```

## Compliance Notes

- All medical data is encrypted at rest
- Access is logged and auditable
- Time-limited access prevents unauthorized sharing
- Privacy-preserving analytics protect patient identity
- Role-based access ensures proper data segregation