from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import os

def create_sample_medical_pdf():
    """Create a sample medical PDF for testing"""
    filename = "sample_medical_report.pdf"
    
    # Create PDF
    c = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    
    # Add title
    c.setFont("Helvetica-Bold", 18)
    c.drawString(100, height - 80, "COMPREHENSIVE MEDICAL REPORT")
    
    # Add patient info
    c.setFont("Helvetica", 12)
    c.drawString(100, height - 120, "Patient: Jane Smith")
    c.drawString(100, height - 140, "Date: January 22, 2025")
    c.drawString(100, height - 160, "Lab ID: MED-2025-001")
    c.drawString(100, height - 180, "Doctor: Dr. Johnson")
    
    # Add test results
    y_position = height - 220
    c.setFont("Helvetica-Bold", 14)
    c.drawString(100, y_position, "LABORATORY RESULTS")
    
    y_position -= 40
    c.setFont("Helvetica", 11)
    
    # Blood Chemistry
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "BLOOD CHEMISTRY:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    blood_tests = [
        "Glucose: 110 mg/dL (High - Normal: 70-100)",
        "Hemoglobin: 11.8 g/dL (Low - Normal: 12.0-16.0)",
        "Hematocrit: 35% (Low - Normal: 36-48)",
        "White Blood Cells: 12.2 K/uL (High - Normal: 4.0-11.0)",
        "Red Blood Cells: 4.5 M/uL (Normal: 4.2-5.4)",
        "Platelets: 180 K/uL (Normal: 150-450)",
    ]
    
    for test in blood_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Lipid Panel
    y_position -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "LIPID PANEL:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    lipid_tests = [
        "Total Cholesterol: 245 mg/dL (High - Normal: <200)",
        "HDL Cholesterol: 38 mg/dL (Low - Normal: >40)",
        "LDL Cholesterol: 165 mg/dL (High - Normal: <100)",
        "Triglycerides: 210 mg/dL (High - Normal: <150)",
    ]
    
    for test in lipid_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Liver Function
    y_position -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "LIVER FUNCTION:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    liver_tests = [
        "ALT: 68 U/L (High - Normal: 7-56)",
        "AST: 58 U/L (High - Normal: 10-40)",
        "Total Bilirubin: 1.5 mg/dL (High - Normal: 0.2-1.2)",
    ]
    
    for test in liver_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Kidney Function
    y_position -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "KIDNEY FUNCTION:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    kidney_tests = [
        "Creatinine: 1.4 mg/dL (High - Normal: 0.6-1.2)",
        "BUN: 28 mg/dL (High - Normal: 7-20)",
        "Uric Acid: 8.2 mg/dL (High - Normal: 3.5-7.2)",
    ]
    
    for test in kidney_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Iron Studies
    y_position -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "IRON STUDIES:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    iron_tests = [
        "Iron: 42 mcg/dL (Low - Normal: 49-181)",
        "TIBC: 485 mcg/dL (High - Normal: 261-462)",
        "Transferrin Saturation: 18% (Low - Normal: 20-50)",
        "Ferritin: 9 ng/mL (Low - Normal: 12-300)",
    ]
    
    for test in iron_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Vitamins
    y_position -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "VITAMINS & MINERALS:")
    y_position -= 25
    c.setFont("Helvetica", 11)
    
    vitamin_tests = [
        "Vitamin D: 22 ng/mL (Low - Normal: 30-100)",
        "Vitamin B12: 180 pg/mL (Low - Normal: 200-900)",
        "Folate: 2.5 ng/mL (Low - Normal: 2.7-17.0)",
        "Calcium: 8.2 mg/dL (Low - Normal: 8.5-10.5)",
    ]
    
    for test in vitamin_tests:
        c.drawString(120, y_position, test)
        y_position -= 18
    
    # Clinical Notes
    y_position -= 20
    c.setFont("Helvetica-Bold", 12)
    c.drawString(100, y_position, "CLINICAL IMPRESSION:")
    y_position -= 25
    c.setFont("Helvetica", 10)
    
    notes = [
        "Multiple abnormalities detected requiring immediate medical attention:",
        "• Elevated glucose suggests diabetes risk",
        "• Low hemoglobin indicates anemia",
        "• High cholesterol increases cardiovascular risk",
        "• Elevated liver enzymes require investigation",
        "• Iron deficiency anemia confirmed",
        "• Multiple vitamin deficiencies noted",
        "",
        "RECOMMENDATIONS:",
        "• Follow up with primary care physician within 1 week",
        "• Endocrinology consultation for diabetes management",
        "• Cardiology evaluation for lipid management",
        "• Iron supplementation and dietary counseling",
        "• Vitamin D and B12 supplementation",
    ]
    
    for note in notes:
        if note:  # Skip empty lines
            c.drawString(120, y_position, note)
        y_position -= 15
        if y_position < 100:  # Start new page if needed
            c.showPage()
            y_position = height - 100
    
    # Add footer
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(100, 60, "This report contains confidential medical information.")
    c.drawString(100, 45, "Sterling Accuris Pathology Laboratory")
    c.drawString(100, 30, "Certified by CAP and CLIA")
    
    c.save()
    print(f"✅ Created sample medical PDF: {filename}")
    print(f"📄 File size: {os.path.getsize(filename)} bytes")
    return filename

if __name__ == "__main__":
    create_sample_medical_pdf()