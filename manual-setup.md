# Manual Setup Guide (No Docker)

## Prerequisites

1. **Python 3.11+** - Download from https://python.org
2. **Node.js 18+** - Download from https://nodejs.org
3. **PostgreSQL** - Download from https://postgresql.org

## Step 1: Database Setup

1. **Install PostgreSQL:**
   - Download and install PostgreSQL
   - Remember the password you set for the `postgres` user

2. **Create database:**
   ```cmd
   # Open Command Prompt as Administrator
   psql -U postgres
   CREATE DATABASE labsystem;
   CREATE USER labuser WITH PASSWORD 'labpass123';
   GRANT ALL PRIVILEGES ON DATABASE labsystem TO labuser;
   \q
   ```

## Step 2: Backend Setup

1. **Navigate to backend folder:**
   ```cmd
   cd backend
   ```

2. **Create virtual environment:**
   ```cmd
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```cmd
   pip install -r requirements.txt
   ```

4. **Create .env file:**
   ```cmd
   copy .env.example .env
   ```

5. **Edit .env file with your settings:**
   ```
   DATABASE_URL=postgresql://labuser:labpass123@localhost/labsystem
   SECRET_KEY=your-secret-key-here-change-this
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   DOWNLOAD_TOKEN_EXPIRE_MINUTES=5
   ENCRYPTION_KEY=your-32-byte-encryption-key-here
   UPLOAD_DIR=./uploads
   ```

6. **Generate encryption key:**
   ```cmd
   python -c "from cryptography.fernet import Fernet; print('ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
   ```
   Copy the output and replace the ENCRYPTION_KEY in your .env file

7. **Create uploads directory:**
   ```cmd
   mkdir uploads
   ```

8. **Start the backend:**
   ```cmd
   uvicorn main:app --reload
   ```

## Step 3: Frontend Setup

1. **Open new Command Prompt and navigate to frontend:**
   ```cmd
   cd frontend
   ```

2. **Install dependencies:**
   ```cmd
   npm install
   ```

3. **Start development server:**
   ```cmd
   npm run dev
   ```

## Step 4: Access the Application

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **API Documentation:** http://localhost:8000/docs

## Troubleshooting

### PostgreSQL Connection Issues
- Make sure PostgreSQL service is running
- Check if the database and user were created correctly
- Verify the DATABASE_URL in .env matches your setup

### Python Issues
- Make sure you're using Python 3.11+
- Activate the virtual environment before running commands
- Install Visual C++ Build Tools if you get compilation errors

### Node.js Issues
- Make sure you're using Node.js 18+
- Clear npm cache: `npm cache clean --force`
- Delete node_modules and reinstall: `rmdir /s node_modules && npm install`