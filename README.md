# 🏥 Secure Lab Report Sharing System

A comprehensive healthcare platform for secure lab report management with intelligent analytics and automated medical insights.

## 🌟 Features

### 🔐 Security & Authentication
- **JWT-based authentication** with role-based access control
- **AES-256 file encryption** for all uploaded reports
- **Time-limited download tokens** for secure file access
- **Comprehensive audit logging** for all system activities
- **Password hashing** with bcrypt
- **Input validation** and sanitization

### 👥 User Roles
- **Patients**: View reports, download files, get health insights
- **Lab Technicians**: Upload reports, manage patient data
- **Administrators**: User management, system monitoring, audit logs

### 🧠 Intelligent Analytics
- **Automatic PDF parsing** with OCR support
- **ML-powered value extraction** from lab reports
- **50+ medical markers** supported (vitamins, minerals, blood work)
- **Personalized health insights** and recommendations
- **Reference range validation** with severity assessment

### 📊 Supported Lab Tests
- **Complete Blood Count (CBC)**: Hemoglobin, WBC, RBC, Platelets
- **Lipid Panel**: Cholesterol, HDL, LDL, Triglycerides
- **Liver Function**: ALT, AST, Bilirubin, Alkaline Phosphatase
- **Kidney Function**: Creatinine, BUN, Uric Acid
- **Thyroid Panel**: TSH, T3, T4
- **Iron Studies**: Iron, TIBC, Transferrin Saturation, Ferritin
- **Vitamins**: D, B12, B6, B9, A, E, C, K
- **Minerals**: Calcium, Magnesium, Phosphorus, Zinc, Copper, Selenium
- **Electrolytes**: Sodium, Potassium, Chloride, Bicarbonate
- **And many more...**

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 14+ (for frontend development)
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/secure-lab-report-system.git
   cd secure-lab-report-system
   ```

2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   ```bash
   # Create .env file
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. **Run the application**
   ```bash
   python simple_app.py
   ```

5. **Access the system**
   - Open your browser to `http://localhost:8002`
   - Use demo accounts (see Demo Accounts section)

## 🔧 Configuration

### Environment Variables
Create a `.env` file in the root directory:

```env
# Security
SECRET_KEY=your-secret-key-here
ENCRYPTION_KEY=your-encryption-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Database
DATABASE_URL=sqlite:///./lab_reports.db

# File Upload
MAX_FILE_SIZE=10485760  # 10MB
UPLOAD_DIR=uploads
```

## 👤 Demo Accounts

The system comes with pre-configured demo accounts:

| Role | Email | Password | Description |
|------|-------|----------|-------------|
| Patient | patient@demo.com | password123 | View reports and analytics |
| Lab Tech | lab@demo.com | password123 | Upload and manage reports |
| Admin | admin@demo.com | password123 | Full system access |

## 🏗️ Architecture

### Backend (FastAPI)
- **Authentication**: JWT tokens with role-based access
- **File Storage**: Encrypted file system with integrity verification
- **Database**: SQLite with SQLAlchemy ORM
- **API**: RESTful endpoints with automatic documentation

### Frontend (React)
- **Single Page Application** with React Router
- **Responsive Design** with Tailwind CSS
- **Real-time Updates** with Axios
- **Component-based Architecture**

### Security Layers
1. **Authentication**: JWT tokens with expiration
2. **Authorization**: Role-based access control
3. **Encryption**: AES-256 for file storage
4. **Integrity**: SHA-256 hashing for file verification
5. **Audit**: Comprehensive logging of all activities
6. **Validation**: Input sanitization and validation

## 📁 Project Structure

```
secure-lab-report-system/
├── backend/                 # FastAPI backend (optional modular structure)
│   ├── auth.py             # Authentication logic
│   ├── encryption.py       # File encryption utilities
│   ├── models.py           # Database models
│   └── routers/            # API route handlers
├── frontend/               # React frontend (optional)
│   ├── src/
│   │   ├── components/     # Reusable components
│   │   ├── pages/          # Page components
│   │   └── contexts/       # React contexts
│   └── package.json
├── uploads/                # Encrypted file storage (auto-created)
├── simple_app.py          # Main application file
├── medical_ml_analyzer.py  # ML-powered medical analysis
├── pdf_reader.py          # Advanced PDF parsing with OCR
├── requirements.txt       # Python dependencies
├── .env.example          # Environment variables template
└── README.md             # This file
```

## 🔬 Medical Analysis Features

### Automatic Value Extraction
- **Pattern Recognition**: Regex patterns for 50+ medical markers
- **OCR Support**: Handles scanned PDFs and image-based reports
- **Confidence Scoring**: ML confidence ratings for extracted values
- **Multiple Formats**: Supports various lab report layouts

### Health Insights
- **Reference Ranges**: Medical standard ranges for all markers
- **Status Assessment**: Normal/High/Low with severity levels
- **Personalized Recommendations**: Tailored health advice
- **Risk Assessment**: Potential health implications

### Supported Report Formats
- **Text-based PDFs**: Direct text extraction
- **Scanned PDFs**: OCR with Tesseract
- **Various Lab Formats**: Metropolis, Quest, LabCorp, and more
- **Custom Formats**: Extensible pattern system

## 🛡️ Security Features

### Data Protection
- **Encryption at Rest**: All files encrypted with AES-256
- **Secure Transmission**: HTTPS for all communications
- **Access Control**: Role-based permissions
- **Audit Trail**: Complete activity logging

### Authentication & Authorization
- **JWT Tokens**: Secure, stateless authentication
- **Password Security**: bcrypt hashing with salt
- **Session Management**: Secure session handling
- **Role Validation**: Endpoint-level permission checks

### File Security
- **Encrypted Storage**: Files encrypted before storage
- **Integrity Verification**: SHA-256 checksums
- **Secure Downloads**: Time-limited download tokens
- **Path Traversal Protection**: Secure filename generation

## 📊 API Documentation

Once running, visit `http://localhost:8002/docs` for interactive API documentation.

### Key Endpoints
- `POST /api/auth/login` - User authentication
- `POST /api/auth/register` - User registration
- `POST /api/reports/upload` - Upload lab reports
- `GET /api/reports/my-reports` - Get user's reports
- `POST /api/analytics/auto-analyze-report/{id}` - Analyze report
- `GET /api/admin/users` - Admin user management

## 🧪 Testing

The project includes comprehensive test suites:

```bash
# Run all tests
python -m pytest

# Test specific functionality
python test_magnesium_analysis.py
python test_comprehensive_nutrition.py
python test_pdf_reading.py
```

## 🚀 Deployment

### Production Considerations
1. **Environment Variables**: Use secure secret keys
2. **Database**: Migrate to PostgreSQL for production
3. **File Storage**: Consider cloud storage (AWS S3, etc.)
4. **HTTPS**: Enable SSL/TLS certificates
5. **Monitoring**: Add logging and monitoring solutions

### Docker Deployment
```bash
# Build and run with Docker
docker-compose up --build
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- **Documentation**: Check the `/docs` endpoint when running
- **Issues**: Report bugs via GitHub Issues
- **Discussions**: Use GitHub Discussions for questions

## 🔄 Changelog

### v1.0.0 (Current)
- ✅ Complete authentication system
- ✅ File encryption and secure storage
- ✅ ML-powered medical analysis
- ✅ 50+ supported lab markers
- ✅ Admin dashboard and user management
- ✅ Comprehensive audit logging
- ✅ Responsive web interface

## 🎯 Roadmap

- [ ] Mobile app development
- [ ] Integration with lab systems (HL7/FHIR)
- [ ] Advanced analytics and trends
- [ ] Multi-language support
- [ ] Telemedicine integration
- [ ] AI-powered health predictions

---

**⚠️ Important**: This system handles sensitive medical data. Ensure compliance with HIPAA, GDPR, and other relevant regulations in your jurisdiction before deploying in production.

**🏥 Medical Disclaimer**: This system provides informational insights only and should not replace professional medical advice. Always consult healthcare professionals for medical decisions.