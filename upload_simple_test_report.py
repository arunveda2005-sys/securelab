import requests

def upload_simple_test_report():
    """Upload a simple test report for UI testing"""
    print("📤 Uploading simple test report for UI testing...")
    
    # Login as lab user
    lab_login = requests.post("http://localhost:8001/api/auth/login", json={
        "email": "lab@demo.com",
        "password": "password123"
    })
    
    if lab_login.status_code != 200:
        print(f"❌ Lab login failed: {lab_login.text}")
        return
    
    lab_token = lab_login.json()["access_token"]
    lab_headers = {"Authorization": f"Bearer {lab_token}"}
    
    # Get patient ID
    patient_login = requests.post("http://localhost:8001/api/auth/login", json={
        "email": "patient@demo.com",
        "password": "password123"
    })
    patient_token = patient_login.json()["access_token"]
    patient_headers = {"Authorization": f"Bearer {patient_token}"}
    
    patient_me = requests.get("http://localhost:8001/api/auth/me", headers=patient_headers)
    patient_id = patient_me.json()["id"]
    
    # Create a simple lab report
    simple_report = """
    BASIC BLOOD TEST RESULTS
    Patient: John Patient
    Date: 2024-01-22
    
    GLUCOSE: 95 mg/dL (Normal: 70-100 mg/dL) NORMAL
    CHOLESTEROL: 180 mg/dL (Normal: <200 mg/dL) NORMAL
    HDL: 45 mg/dL (Normal: >40 mg/dL) NORMAL
    HEMOGLOBIN: 14.2 g/dL (Normal: 12.0-16.0 g/dL) NORMAL
    
    All values within normal limits.
    """.encode('utf-8')
    
    # Upload the report
    files = {"file": ("normal_blood_test.txt", simple_report, "text/plain")}
    data = {
        "patient_id": patient_id,
        "test_type": "Normal Blood Test - UI Test",
        "test_date": "2024-01-22T14:00:00"
    }
    
    upload_response = requests.post(
        "http://localhost:8001/api/reports/upload",
        headers=lab_headers,
        files=files,
        data=data
    )
    
    if upload_response.status_code == 200:
        report_data = upload_response.json()
        print(f"✅ Test report uploaded successfully!")
        print(f"📄 Report ID: {report_data['id']}")
        print(f"📄 Test Type: {report_data['test_type']}")
        print("\n🌐 Now test the UI:")
        print("1. Go to http://localhost:8001")
        print("2. Login as patient@demo.com / password123")
        print("3. Go to Analytics tab")
        print("4. Click 'Analyze Report' button")
        print("5. You should see the analysis results appear!")
    else:
        print(f"❌ Upload failed: {upload_response.text}")

if __name__ == "__main__":
    upload_simple_test_report()