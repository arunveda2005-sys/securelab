import requests

def upload_iron_studies_report():
    """Upload the Iron Studies report for testing"""
    print("🧪 Uploading Iron Studies report for testing...")
    
    # Login as lab user
    lab_login = requests.post("http://localhost:8002/api/auth/login", json={
        "email": "lab@demo.com",
        "password": "password123"
    })
    
    if lab_login.status_code != 200:
        print(f"❌ Lab login failed: {lab_login.text}")
        return
    
    lab_token = lab_login.json()["access_token"]
    lab_headers = {"Authorization": f"Bearer {lab_token}"}
    
    # Get patient ID
    patient_login = requests.post("http://localhost:8002/api/auth/login", json={
        "email": "patient@demo.com",
        "password": "password123"
    })
    patient_token = patient_login.json()["access_token"]
    patient_headers = {"Authorization": f"Bearer {patient_token}"}
    
    patient_me = requests.get("http://localhost:8002/api/auth/me", headers=patient_headers)
    patient_id = patient_me.json()["id"]
    
    # Create Iron Studies report content
    iron_report = """
    LABORATORY TEST REPORT
    Patient Information: Lyubochka Svetka
    
    Iron Studies
    Test                                Result      Unit        Biological Ref. Interval
    Iron                               103.00      micro g/dL   49 - 181
    Pyridyl azo Dye
    Total Iron Binding Capacity (TIBC) 352.00                  261 - 462
    Transferrin Saturation %           29.26       %           Children : >16
                                                               Adult : 20 - 50
    Calculated
    
    Dr. Purvish Darji                  Dr. Sanjeev Shah        Dr.Yash Shah
    MD(Path)                           MD Path                 MD Path
    
    This is an Electronically Authenticated Report.
    
    Sterling Accuris Pathology Laboratory
    """.encode('utf-8')
    
    # Upload the report
    files = {"file": ("iron_studies_report.txt", iron_report, "text/plain")}
    data = {
        "patient_id": patient_id,
        "test_type": "Iron Studies - Complete Panel",
        "test_date": "2024-01-22T10:00:00"
    }
    
    upload_response = requests.post(
        "http://localhost:8002/api/reports/upload",
        headers=lab_headers,
        files=files,
        data=data
    )
    
    if upload_response.status_code == 200:
        report_data = upload_response.json()
        print(f"✅ Iron Studies report uploaded successfully!")
        print(f"📄 Report ID: {report_data['id']}")
        print(f"📄 Test Type: {report_data['test_type']}")
        
        # Test automatic analysis
        print("\n🤖 Testing automatic analysis...")
        analysis_response = requests.post(
            f"http://localhost:8002/api/analytics/auto-analyze-report/{report_data['id']}",
            headers=patient_headers
        )
        
        if analysis_response.status_code == 200:
            analysis_data = analysis_response.json()
            print(f"✅ Analysis completed!")
            print(f"📊 Extracted {len(analysis_data.get('values', []))} lab values")
            
            if analysis_data.get('values'):
                print("\n🔬 EXTRACTED VALUES:")
                for value in analysis_data['values']:
                    print(f"   • {value['test_name'].upper()}: {value['value']} {value['unit']}")
            
            insights = analysis_data.get('insights', {})
            if insights.get('insights'):
                print(f"\n📊 HEALTH INSIGHTS:")
                print(f"Summary: {insights['summary']}")
                
                print("\n🔬 DETAILED FINDINGS:")
                for insight in insights['insights']:
                    status_icon = "🔺" if insight['status'] == 'high' else "🔽" if insight['status'] == 'low' else "✅"
                    print(f"{status_icon} {insight['message']}")
                    print(f"   Value: {insight['value']} {insight['unit']} (Normal: {insight['reference_range']})")
                
                if insights.get('recommendations'):
                    print("\n💡 RECOMMENDATIONS:")
                    for i, rec in enumerate(insights['recommendations'], 1):
                        print(f"{i}. {rec}")
        else:
            print(f"❌ Analysis failed: {analysis_response.text}")
        
        print("\n🌐 Now test the UI:")
        print("1. Go to http://localhost:8002")
        print("2. Login as patient@demo.com / password123")
        print("3. Go to Analytics tab")
        print("4. Click 'Analyze Report' on the Iron Studies report")
        print("5. You should see Iron, TIBC, and Transferrin Saturation analysis!")
    else:
        print(f"❌ Upload failed: {upload_response.text}")

if __name__ == "__main__":
    upload_iron_studies_report()