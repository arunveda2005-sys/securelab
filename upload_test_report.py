import requests
import json

def upload_test_report():
    print("🔬 Uploading test report for admin view...")
    
    # Step 1: Get current users to find a lab user
    users_response = requests.get("http://localhost:8000/api/debug/users")
    if users_response.status_code != 200:
        print("❌ Failed to get users")
        return
    
    users_data = users_response.json()
    lab_user = None
    patient_user = None
    
    for user in users_data['users']:
        if user['role'] == 'LAB':
            lab_user = user
        elif user['role'] == 'PATIENT':
            patient_user = user
    
    if not lab_user or not patient_user:
        print("❌ Need both LAB and PATIENT users")
        return
    
    print(f"🔬 Found lab user: {lab_user['email']}")
    print(f"👤 Found patient user: {patient_user['email']}")
    
    # Step 2: Register new lab user with known password
    print("🔬 Registering new lab user...")
    lab_register = requests.post("http://localhost:8000/api/auth/register", json={
        "email": "testlab@demo.com",
        "password": "password123",
        "full_name": "Test Lab User",
        "role": "LAB"
    })
    
    if lab_register.status_code == 200:
        print("✅ New lab user registered!")
        lab_email = "testlab@demo.com"
    else:
        print("⚠️ Lab user might already exist, trying existing one...")
        lab_email = lab_user['email']
    
    # Step 3: Login as lab user
    print(f"🔑 Logging in as lab user: {lab_email}")
    lab_login = requests.post("http://localhost:8000/api/auth/login", json={
        "email": lab_email,
        "password": "password123"
    })
    
    if lab_login.status_code != 200:
        print(f"❌ Lab login failed: {lab_login.text}")
        return
    
    lab_token = lab_login.json()["access_token"]
    lab_headers = {"Authorization": f"Bearer {lab_token}"}
    print("✅ Lab login successful!")
    
    # Step 4: Upload test report
    print("📤 Uploading test report...")
    test_content = b"This is a test report for admin view verification."
    files = {"file": ("admin_test_report.pdf", test_content, "application/pdf")}
    data = {
        "patient_id": patient_user['id'],
        "test_type": "Admin View Test Report",
        "test_date": "2024-01-22T16:00:00"
    }
    
    upload_response = requests.post(
        "http://localhost:8000/api/reports/upload",
        headers=lab_headers,
        files=files,
        data=data
    )
    
    if upload_response.status_code != 200:
        print(f"❌ Upload failed: {upload_response.text}")
        return
    
    report_data = upload_response.json()
    print(f"✅ Report uploaded successfully!")
    print(f"📄 Report ID: {report_data['id']}")
    print(f"📄 Test Type: {report_data['test_type']}")
    
    # Step 5: Verify admin can see the report
    print("👑 Verifying admin can see the report...")
    admin_login = requests.post("http://localhost:8000/api/auth/login", json={
        "email": "admin@demo.com",
        "password": "password123"
    })
    
    if admin_login.status_code != 200:
        print(f"❌ Admin login failed: {admin_login.text}")
        return
    
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    
    admin_reports_response = requests.get("http://localhost:8000/api/admin/reports", headers=admin_headers)
    
    if admin_reports_response.status_code == 200:
        admin_reports = admin_reports_response.json()
        print(f"✅ Admin can see {admin_reports['total']} reports!")
        
        if admin_reports['reports']:
            for report in admin_reports['reports']:
                print(f"📄 Report: {report['test_type']} (ID: {report['id']})")
                print(f"   Patient: {report.get('patient_name', 'N/A')} ({report.get('patient_email', 'N/A')})")
                print(f"   Lab: {report.get('lab_name', 'N/A')} ({report.get('lab_email', 'N/A')})")
        
        print("\n🎉 SUCCESS: Admin reports functionality is working!")
        print("Now check the admin UI at: http://localhost:8000")
        print("Login as admin and go to 'System Health' tab to see the reports.")
    else:
        print(f"❌ Admin reports check failed: {admin_reports_response.text}")

if __name__ == "__main__":
    upload_test_report()