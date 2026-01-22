"""
Advanced Medical Lab Report ML Analyzer
Trains on medical report patterns and provides accurate analysis
"""

import re
import json
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import pickle
import os
from pdf_reader import extract_text_from_medical_file

@dataclass
class LabValue:
    test_name: str
    value: float
    unit: str
    reference_range: str
    status: str
    confidence: float

@dataclass
class MedicalInsight:
    test_name: str
    value: float
    unit: str
    status: str
    severity: str
    message: str
    recommendations: List[str]
    risk_factors: List[str]
    confidence: float

class MedicalLabAnalyzer:
    def __init__(self):
        self.lab_patterns = self._initialize_patterns()
        self.reference_ranges = self._initialize_reference_ranges()
        self.medical_knowledge = self._initialize_medical_knowledge()
        self.trained_patterns = self._load_or_create_training_data()
    
    def _initialize_patterns(self) -> Dict[str, List[str]]:
        """Initialize comprehensive lab test patterns based on real medical reports"""
        return {
            # Blood Sugar Tests
            'glucose': [
                r'(?:fasting\s+)?glucose[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'blood\s+sugar[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'random\s+glucose[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'glucose\s+(?:level)?[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            
            # Complete Blood Count (CBC)
            'hemoglobin': [
                r'hemoglobin[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
                r'hb[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
                r'haemoglobin[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
            ],
            'hematocrit': [
                r'hematocrit[:\s]*(\d+\.?\d*)\s*(%)',
                r'hct[:\s]*(\d+\.?\d*)\s*(%)',
                r'packed\s+cell\s+volume[:\s]*(\d+\.?\d*)\s*(%)',
            ],
            'white_blood_cells': [
                r'white\s+blood\s+cells?[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
                r'wbc[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
                r'leukocytes?[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
            ],
            'red_blood_cells': [
                r'red\s+blood\s+cells?[:\s]*(\d+\.?\d*)\s*(m/ul|10\^6/ul|/ul)',
                r'rbc[:\s]*(\d+\.?\d*)\s*(m/ul|10\^6/ul|/ul)',
                r'erythrocytes?[:\s]*(\d+\.?\d*)\s*(m/ul|10\^6/ul|/ul)',
            ],
            'platelets': [
                r'platelets?[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
                r'plt[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
                r'thrombocytes?[:\s]*(\d+\.?\d*)\s*(k/ul|10\^3/ul|/ul)',
            ],
            'mcv': [
                r'mean\s+corpuscular\s+volume[:\s]*(\d+\.?\d*)\s*(fl)',
                r'mcv[:\s]*(\d+\.?\d*)\s*(fl)',
            ],
            
            # Lipid Panel
            'total_cholesterol': [
                r'total\s+cholesterol[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'cholesterol\s+total[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'cholesterol[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'hdl_cholesterol': [
                r'hdl\s+cholesterol[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'hdl[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'high\s+density\s+lipoprotein[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'ldl_cholesterol': [
                r'ldl\s+cholesterol[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'ldl[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'low\s+density\s+lipoprotein[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'triglycerides': [
                r'triglycerides?[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'tg[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            
            # Liver Function Tests
            'alt': [
                r'alt[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
                r'alanine\s+aminotransferase[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
                r'sgpt[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
            ],
            'ast': [
                r'ast[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
                r'aspartate\s+aminotransferase[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
                r'sgot[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
            ],
            'bilirubin_total': [
                r'total\s+bilirubin[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
                r'bilirubin\s+total[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
            ],
            'alkaline_phosphatase': [
                r'alkaline\s+phosphatase[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
                r'alp[:\s]*(\d+\.?\d*)\s*(u/l|iu/l)',
            ],
            
            # Kidney Function Tests
            'creatinine': [
                r'creatinine[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
                r'serum\s+creatinine[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
            ],
            'bun': [
                r'bun[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'blood\s+urea\s+nitrogen[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'urea[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'uric_acid': [
                r'uric\s+acid[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
                r'urate[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
            ],
            
            # Thyroid Function Tests
            'tsh': [
                r'tsh[:\s]*(\d+\.?\d*)\s*(miu/l|uiu/ml)',
                r'thyroid\s+stimulating\s+hormone[:\s]*(\d+\.?\d*)\s*(miu/l|uiu/ml)',
            ],
            't3': [
                r't3[:\s]*(\d+\.?\d*)\s*(ng/dl|nmol/l)',
                r'triiodothyronine[:\s]*(\d+\.?\d*)\s*(ng/dl|nmol/l)',
            ],
            't4': [
                r't4[:\s]*(\d+\.?\d*)\s*(ug/dl|nmol/l)',
                r'thyroxine[:\s]*(\d+\.?\d*)\s*(ug/dl|nmol/l)',
            ],
            
            # Iron Studies
            'iron': [
                r'iron[:\s]*(\d+\.?\d*)\s*(?:micro\s*g/dl|mcg/dl|μg/dl|ug/dl)',
                r'serum\s+iron[:\s]*(\d+\.?\d*)\s*(?:micro\s*g/dl|mcg/dl|μg/dl|ug/dl)',
            ],
            'tibc': [
                r'total\s+iron\s+binding\s+capacity[:\s]*(\d+\.?\d*)\s*(?:micro\s*g/dl|mcg/dl|μg/dl|ug/dl)',
                r'tibc[:\s]*(\d+\.?\d*)\s*(?:micro\s*g/dl|mcg/dl|μg/dl|ug/dl)',
            ],
            'transferrin_saturation': [
                r'transferrin\s+saturation[:\s]*(\d+\.?\d*)\s*(%)',
                r'iron\s+saturation[:\s]*(\d+\.?\d*)\s*(%)',
            ],
            'ferritin': [
                r'ferritin[:\s]*(\d+\.?\d*)\s*(ng/ml|ug/l)',
                r'serum\s+ferritin[:\s]*(\d+\.?\d*)\s*(ng/ml|ug/l)',
            ],
            
            # Vitamins - Comprehensive
            'vitamin_d': [
                r'vitamin\s+d[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'25\s*\(\s*oh\s*\)\s*vitamin\s+d[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'25\s*hydroxy\s*vitamin\s+d[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'calcidiol[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
            ],
            'vitamin_b12': [
                r'vitamin\s+b12[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
                r'b12[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
                r'cobalamin[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
                r'cyanocobalamin[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
            ],
            'folate': [
                r'folate[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'folic\s+acid[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'vitamin\s+b9[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
            ],
            'vitamin_b6': [
                r'vitamin\s+b6[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'pyridoxal\s+5\s*phosphate[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'pyridoxine[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
            ],
            'vitamin_a': [
                r'vitamin\s+a[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
                r'retinol[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
            ],
            'vitamin_e': [
                r'vitamin\s+e[:\s]*(\d+\.?\d*)\s*(mg/l|umol/l)',
                r'alpha\s*tocopherol[:\s]*(\d+\.?\d*)\s*(mg/l|umol/l)',
                r'tocopherol[:\s]*(\d+\.?\d*)\s*(mg/l|umol/l)',
            ],
            'vitamin_c': [
                r'vitamin\s+c[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
                r'ascorbic\s+acid[:\s]*(\d+\.?\d*)\s*(mg/dl|umol/l)',
            ],
            'vitamin_k': [
                r'vitamin\s+k[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
                r'phylloquinone[:\s]*(\d+\.?\d*)\s*(ng/ml|nmol/l)',
            ],
            
            # Minerals & Trace Elements
            'calcium': [
                r'calcium[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'serum\s+calcium[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'magnesium': [
                r'magnesium[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'serum\s+magnesium[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'magnesium,\s*serum[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'magnesium\s*,\s*serum[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'phosphorus': [
                r'phosphorus[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'phosphate[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
                r'serum\s+phosphorus[:\s]*(\d+\.?\d*)\s*(mg/dl|mmol/l)',
            ],
            'zinc': [
                r'zinc[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
                r'serum\s+zinc[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
            ],
            'copper': [
                r'copper[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
                r'serum\s+copper[:\s]*(\d+\.?\d*)\s*(ug/dl|umol/l)',
            ],
            'selenium': [
                r'selenium[:\s]*(\d+\.?\d*)\s*(ug/l|umol/l)',
                r'serum\s+selenium[:\s]*(\d+\.?\d*)\s*(ug/l|umol/l)',
            ],
            'chromium': [
                r'chromium[:\s]*(\d+\.?\d*)\s*(ug/l|nmol/l)',
                r'serum\s+chromium[:\s]*(\d+\.?\d*)\s*(ug/l|nmol/l)',
            ],
            'manganese': [
                r'manganese[:\s]*(\d+\.?\d*)\s*(ug/l|nmol/l)',
                r'serum\s+manganese[:\s]*(\d+\.?\d*)\s*(ug/l|nmol/l)',
            ],
            
            # Protein & Energy-Related
            'total_protein': [
                r'total\s+protein[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
                r'protein\s+total[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
            ],
            'albumin': [
                r'albumin[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
                r'serum\s+albumin[:\s]*(\d+\.?\d*)\s*(g/dl|g/l)',
            ],
            'prealbumin': [
                r'prealbumin[:\s]*(\d+\.?\d*)\s*(mg/dl|mg/l)',
                r'transthyretin[:\s]*(\d+\.?\d*)\s*(mg/dl|mg/l)',
            ],
            
            # Electrolytes
            'sodium': [
                r'sodium[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
                r'na[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
            ],
            'potassium': [
                r'potassium[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
                r'k[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
            ],
            'chloride': [
                r'chloride[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
                r'cl[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
            ],
            'bicarbonate': [
                r'bicarbonate[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
                r'co2[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
                r'hco3[:\s]*(\d+\.?\d*)\s*(meq/l|mmol/l)',
            ],
            
            # Functional Nutrient Markers
            'homocysteine': [
                r'homocysteine[:\s]*(\d+\.?\d*)\s*(umol/l|mg/l)',
                r'total\s+homocysteine[:\s]*(\d+\.?\d*)\s*(umol/l|mg/l)',
            ],
            'methylmalonic_acid': [
                r'methylmalonic\s+acid[:\s]*(\d+\.?\d*)\s*(nmol/l|ug/ml)',
                r'mma[:\s]*(\d+\.?\d*)\s*(nmol/l|ug/ml)',
            ],
            
            # Bone-Related Nutrients
            'pth': [
                r'parathyroid\s+hormone[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
                r'pth[:\s]*(\d+\.?\d*)\s*(pg/ml|pmol/l)',
            ],
            
            # Cardiac Markers
            'troponin': [
                r'troponin[:\s]*(\d+\.?\d*)\s*(ng/ml|ug/l)',
                r'cardiac\s+troponin[:\s]*(\d+\.?\d*)\s*(ng/ml|ug/l)',
            ],
            'ck_mb': [
                r'ck\s*-?\s*mb[:\s]*(\d+\.?\d*)\s*(ng/ml|u/l)',
                r'creatine\s+kinase\s+mb[:\s]*(\d+\.?\d*)\s*(ng/ml|u/l)',
            ],
            
            # Inflammatory Markers
            'esr': [
                r'esr[:\s]*(\d+\.?\d*)\s*(mm/hr)',
                r'erythrocyte\s+sedimentation\s+rate[:\s]*(\d+\.?\d*)\s*(mm/hr)',
            ],
            'crp': [
                r'c\s*-?\s*reactive\s+protein[:\s]*(\d+\.?\d*)\s*(mg/l|mg/dl)',
                r'crp[:\s]*(\d+\.?\d*)\s*(mg/l|mg/dl)',
            ],
            
            # Special Nutritional Tests
            'carnitine': [
                r'carnitine[:\s]*(\d+\.?\d*)\s*(umol/l|mg/l)',
                r'l\s*carnitine[:\s]*(\d+\.?\d*)\s*(umol/l|mg/l)',
            ],
            'choline': [
                r'choline[:\s]*(\d+\.?\d*)\s*(umol/l|mg/l)',
            ],
            'coenzyme_q10': [
                r'coenzyme\s+q10[:\s]*(\d+\.?\d*)\s*(ug/ml|umol/l)',
                r'coq10[:\s]*(\d+\.?\d*)\s*(ug/ml|umol/l)',
                r'ubiquinone[:\s]*(\d+\.?\d*)\s*(ug/ml|umol/l)',
            ],
            
            # Thyroid-Related Nutrients
            'iodine': [
                r'iodine[:\s]*(\d+\.?\d*)\s*(ug/l|umol/l)',
                r'urine\s+iodine[:\s]*(\d+\.?\d*)\s*(ug/l|umol/l)',
            ],
        }
    
    def _initialize_reference_ranges(self) -> Dict[str, Dict]:
        """Initialize comprehensive reference ranges for all lab tests including nutritional markers"""
        return {
            # Blood Sugar
            'glucose': {'normal': (70, 100), 'unit': 'mg/dL', 'name': 'Glucose (Fasting)'},
            
            # Complete Blood Count
            'hemoglobin': {'normal': (12.0, 16.0), 'unit': 'g/dL', 'name': 'Hemoglobin'},
            'hematocrit': {'normal': (36, 48), 'unit': '%', 'name': 'Hematocrit'},
            'white_blood_cells': {'normal': (4.0, 11.0), 'unit': 'K/uL', 'name': 'White Blood Cells'},
            'red_blood_cells': {'normal': (4.2, 5.4), 'unit': 'M/uL', 'name': 'Red Blood Cells'},
            'platelets': {'normal': (150, 450), 'unit': 'K/uL', 'name': 'Platelets'},
            'mcv': {'normal': (80, 100), 'unit': 'fL', 'name': 'Mean Corpuscular Volume'},
            
            # Lipid Panel
            'total_cholesterol': {'normal': (0, 200), 'unit': 'mg/dL', 'name': 'Total Cholesterol'},
            'hdl_cholesterol': {'normal': (40, 999), 'unit': 'mg/dL', 'name': 'HDL Cholesterol'},
            'ldl_cholesterol': {'normal': (0, 100), 'unit': 'mg/dL', 'name': 'LDL Cholesterol'},
            'triglycerides': {'normal': (0, 150), 'unit': 'mg/dL', 'name': 'Triglycerides'},
            
            # Liver Function
            'alt': {'normal': (7, 56), 'unit': 'U/L', 'name': 'ALT (Liver Enzyme)'},
            'ast': {'normal': (10, 40), 'unit': 'U/L', 'name': 'AST (Liver Enzyme)'},
            'bilirubin_total': {'normal': (0.2, 1.2), 'unit': 'mg/dL', 'name': 'Total Bilirubin'},
            'alkaline_phosphatase': {'normal': (44, 147), 'unit': 'U/L', 'name': 'Alkaline Phosphatase'},
            
            # Kidney Function
            'creatinine': {'normal': (0.6, 1.2), 'unit': 'mg/dL', 'name': 'Creatinine'},
            'bun': {'normal': (7, 20), 'unit': 'mg/dL', 'name': 'Blood Urea Nitrogen'},
            'uric_acid': {'normal': (3.5, 7.2), 'unit': 'mg/dL', 'name': 'Uric Acid'},
            
            # Thyroid Function
            'tsh': {'normal': (0.4, 4.0), 'unit': 'mIU/L', 'name': 'Thyroid Stimulating Hormone'},
            't3': {'normal': (80, 200), 'unit': 'ng/dL', 'name': 'Triiodothyronine (T3)'},
            't4': {'normal': (5.0, 12.0), 'unit': 'ug/dL', 'name': 'Thyroxine (T4)'},
            
            # Iron Studies
            'iron': {'normal': (49, 181), 'unit': 'mcg/dL', 'name': 'Iron'},
            'tibc': {'normal': (261, 462), 'unit': 'mcg/dL', 'name': 'Total Iron Binding Capacity'},
            'transferrin_saturation': {'normal': (20, 50), 'unit': '%', 'name': 'Transferrin Saturation'},
            'ferritin': {'normal': (12, 300), 'unit': 'ng/mL', 'name': 'Ferritin'},
            
            # Vitamins - Comprehensive
            'vitamin_d': {'normal': (30, 100), 'unit': 'ng/mL', 'name': 'Vitamin D (25-OH)'},
            'vitamin_b12': {'normal': (200, 900), 'unit': 'pg/mL', 'name': 'Vitamin B12 (Cobalamin)'},
            'folate': {'normal': (2.7, 17.0), 'unit': 'ng/mL', 'name': 'Folate (Vitamin B9)'},
            'vitamin_b6': {'normal': (5, 50), 'unit': 'ng/mL', 'name': 'Vitamin B6 (Pyridoxal-5-phosphate)'},
            'vitamin_a': {'normal': (30, 65), 'unit': 'ug/dL', 'name': 'Vitamin A (Retinol)'},
            'vitamin_e': {'normal': (5.5, 17.0), 'unit': 'mg/L', 'name': 'Vitamin E (Alpha-tocopherol)'},
            'vitamin_c': {'normal': (0.4, 2.0), 'unit': 'mg/dL', 'name': 'Vitamin C (Ascorbic Acid)'},
            'vitamin_k': {'normal': (0.13, 1.19), 'unit': 'ng/mL', 'name': 'Vitamin K'},
            
            # Minerals & Trace Elements
            'calcium': {'normal': (8.5, 10.5), 'unit': 'mg/dL', 'name': 'Calcium'},
            'magnesium': {'normal': (1.7, 2.2), 'unit': 'mg/dL', 'name': 'Magnesium'},
            'phosphorus': {'normal': (2.5, 4.5), 'unit': 'mg/dL', 'name': 'Phosphorus'},
            'zinc': {'normal': (70, 120), 'unit': 'ug/dL', 'name': 'Zinc'},
            'copper': {'normal': (70, 140), 'unit': 'ug/dL', 'name': 'Copper'},
            'selenium': {'normal': (70, 150), 'unit': 'ug/L', 'name': 'Selenium'},
            'chromium': {'normal': (0.1, 0.5), 'unit': 'ug/L', 'name': 'Chromium'},
            'manganese': {'normal': (4, 15), 'unit': 'ug/L', 'name': 'Manganese'},
            
            # Protein & Energy-Related
            'total_protein': {'normal': (6.0, 8.3), 'unit': 'g/dL', 'name': 'Total Protein'},
            'albumin': {'normal': (3.5, 5.0), 'unit': 'g/dL', 'name': 'Albumin'},
            'prealbumin': {'normal': (15, 35), 'unit': 'mg/dL', 'name': 'Prealbumin'},
            
            # Electrolytes
            'sodium': {'normal': (136, 145), 'unit': 'mEq/L', 'name': 'Sodium'},
            'potassium': {'normal': (3.5, 5.0), 'unit': 'mEq/L', 'name': 'Potassium'},
            'chloride': {'normal': (98, 107), 'unit': 'mEq/L', 'name': 'Chloride'},
            'bicarbonate': {'normal': (22, 28), 'unit': 'mEq/L', 'name': 'Bicarbonate (CO2)'},
            
            # Functional Nutrient Markers
            'homocysteine': {'normal': (4, 15), 'unit': 'umol/L', 'name': 'Homocysteine'},
            'methylmalonic_acid': {'normal': (87, 318), 'unit': 'nmol/L', 'name': 'Methylmalonic Acid'},
            
            # Bone-Related Nutrients
            'pth': {'normal': (15, 65), 'unit': 'pg/mL', 'name': 'Parathyroid Hormone'},
            
            # Cardiac Markers
            'troponin': {'normal': (0, 0.04), 'unit': 'ng/mL', 'name': 'Troponin'},
            'ck_mb': {'normal': (0, 6.3), 'unit': 'ng/mL', 'name': 'CK-MB'},
            
            # Inflammatory Markers
            'esr': {'normal': (0, 30), 'unit': 'mm/hr', 'name': 'ESR'},
            'crp': {'normal': (0, 3.0), 'unit': 'mg/L', 'name': 'C-Reactive Protein'},
            
            # Special Nutritional Tests
            'carnitine': {'normal': (20, 60), 'unit': 'umol/L', 'name': 'Carnitine'},
            'choline': {'normal': (7, 20), 'unit': 'umol/L', 'name': 'Choline'},
            'coenzyme_q10': {'normal': (0.5, 1.5), 'unit': 'ug/mL', 'name': 'Coenzyme Q10'},
            
            # Thyroid-Related Nutrients
            'iodine': {'normal': (100, 199), 'unit': 'ug/L', 'name': 'Iodine'},
        }
    
    def _initialize_medical_knowledge(self) -> Dict[str, Dict]:
        """Initialize comprehensive medical knowledge base for recommendations and risk assessment"""
        return {
            # Blood Sugar
            'glucose': {
                'high_risks': ['Diabetes', 'Insulin resistance', 'Metabolic syndrome', 'Cardiovascular disease'],
                'high_recommendations': [
                    'Consult endocrinologist for diabetes evaluation',
                    'Implement low-glycemic diet',
                    'Increase physical activity',
                    'Monitor blood sugar regularly',
                    'Consider diabetes medication if prescribed'
                ],
                'low_risks': ['Hypoglycemia', 'Adrenal insufficiency', 'Liver disease'],
                'low_recommendations': [
                    'Eat regular meals to maintain blood sugar',
                    'Consult physician about hypoglycemia',
                    'Carry glucose tablets if prescribed',
                    'Avoid prolonged fasting'
                ]
            },
            
            # Blood Count
            'hemoglobin': {
                'high_risks': ['Polycythemia', 'Dehydration', 'Heart disease', 'Lung disease'],
                'high_recommendations': [
                    'Consult hematologist',
                    'Stay well hydrated',
                    'Monitor for blood clots',
                    'Avoid smoking'
                ],
                'low_risks': ['Iron deficiency anemia', 'Chronic disease', 'Blood loss', 'Nutritional deficiency'],
                'low_recommendations': [
                    'Increase iron-rich foods (red meat, spinach, beans)',
                    'Consider iron supplementation',
                    'Investigate source of blood loss',
                    'Include vitamin C to enhance iron absorption'
                ]
            },
            
            # Lipids
            'total_cholesterol': {
                'high_risks': ['Heart disease', 'Stroke', 'Atherosclerosis'],
                'high_recommendations': [
                    'Adopt heart-healthy diet (Mediterranean diet)',
                    'Increase physical activity',
                    'Consider statin therapy',
                    'Reduce saturated fat intake',
                    'Increase fiber consumption'
                ],
                'low_risks': ['Malnutrition', 'Liver disease', 'Hyperthyroidism'],
                'low_recommendations': [
                    'Ensure adequate nutrition',
                    'Consult physician about liver function',
                    'Include healthy fats in diet'
                ]
            },
            
            # Iron Studies
            'iron': {
                'high_risks': ['Iron overload', 'Hemochromatosis', 'Liver damage'],
                'high_recommendations': [
                    'Avoid iron supplements',
                    'Limit iron-rich foods',
                    'Consult hematologist',
                    'Regular monitoring',
                    'Avoid vitamin C with meals'
                ],
                'low_risks': ['Iron deficiency anemia', 'Heavy menstrual bleeding', 'Poor absorption'],
                'low_recommendations': [
                    'Increase iron-rich foods',
                    'Consider iron supplementation',
                    'Investigate cause of iron deficiency',
                    'Take iron with vitamin C'
                ]
            },
            'ferritin': {
                'high_risks': ['Iron overload', 'Hemochromatosis', 'Inflammation', 'Liver disease'],
                'high_recommendations': [
                    'Consult hematologist for iron overload evaluation',
                    'Avoid iron supplements',
                    'Regular blood donation if appropriate',
                    'Monitor liver function'
                ],
                'low_risks': ['Iron deficiency', 'Chronic blood loss', 'Poor iron stores'],
                'low_recommendations': [
                    'Iron supplementation under medical supervision',
                    'Increase dietary iron intake',
                    'Investigate underlying causes',
                    'Monitor response to treatment'
                ]
            },
            
            # Vitamins
            'vitamin_d': {
                'high_risks': ['Kidney stones', 'Hypercalcemia', 'Kidney damage'],
                'high_recommendations': [
                    'Reduce vitamin D supplementation',
                    'Monitor calcium levels',
                    'Consult physician',
                    'Increase fluid intake'
                ],
                'low_risks': ['Bone disease', 'Osteoporosis', 'Immune dysfunction', 'Depression'],
                'low_recommendations': [
                    'Increase sun exposure safely (15-20 minutes daily)',
                    'Consider vitamin D3 supplementation (1000-2000 IU)',
                    'Include vitamin D-rich foods (fatty fish, fortified milk)',
                    'Take with fat for better absorption'
                ]
            },
            'vitamin_b12': {
                'high_risks': ['Rare - usually not concerning'],
                'high_recommendations': [
                    'Review B12 supplementation',
                    'Monitor kidney function'
                ],
                'low_risks': ['Pernicious anemia', 'Neurological problems', 'Fatigue', 'Memory issues'],
                'low_recommendations': [
                    'B12 supplementation (sublingual or injection)',
                    'Include B12-rich foods (meat, fish, dairy)',
                    'Consider methylcobalamin form',
                    'Monitor homocysteine levels'
                ]
            },
            'folate': {
                'high_risks': ['Masking B12 deficiency'],
                'high_recommendations': [
                    'Ensure adequate B12 levels',
                    'Monitor B12 status'
                ],
                'low_risks': ['Neural tube defects', 'Anemia', 'Cardiovascular disease'],
                'low_recommendations': [
                    'Increase leafy green vegetables',
                    'Consider folate supplementation',
                    'Include fortified grains',
                    'Ensure adequate B12 intake'
                ]
            },
            'vitamin_b6': {
                'high_risks': ['Peripheral neuropathy', 'Nerve damage'],
                'high_recommendations': [
                    'Reduce B6 supplementation',
                    'Monitor neurological symptoms',
                    'Consult physician'
                ],
                'low_risks': ['Anemia', 'Skin disorders', 'Depression', 'Immune dysfunction'],
                'low_recommendations': [
                    'Include B6-rich foods (poultry, fish, potatoes)',
                    'Consider B-complex supplementation',
                    'Monitor homocysteine levels'
                ]
            },
            'vitamin_a': {
                'high_risks': ['Liver toxicity', 'Birth defects', 'Bone problems'],
                'high_recommendations': [
                    'Reduce vitamin A supplementation',
                    'Avoid high-dose supplements',
                    'Monitor liver function'
                ],
                'low_risks': ['Night blindness', 'Immune dysfunction', 'Skin problems'],
                'low_recommendations': [
                    'Include beta-carotene rich foods (carrots, sweet potatoes)',
                    'Consider moderate supplementation',
                    'Include healthy fats for absorption'
                ]
            },
            'vitamin_c': {
                'high_risks': ['Kidney stones', 'Digestive upset'],
                'high_recommendations': [
                    'Reduce vitamin C supplementation',
                    'Increase fluid intake',
                    'Monitor kidney function'
                ],
                'low_risks': ['Scurvy', 'Poor wound healing', 'Immune dysfunction'],
                'low_recommendations': [
                    'Increase citrus fruits and vegetables',
                    'Consider vitamin C supplementation (500-1000mg)',
                    'Take with iron for better absorption'
                ]
            },
            
            # Minerals
            'calcium': {
                'high_risks': ['Kidney stones', 'Cardiovascular calcification', 'Constipation'],
                'high_recommendations': [
                    'Reduce calcium supplementation',
                    'Ensure adequate magnesium intake',
                    'Monitor kidney function',
                    'Increase fluid intake'
                ],
                'low_risks': ['Osteoporosis', 'Bone fractures', 'Muscle cramps'],
                'low_recommendations': [
                    'Increase dairy products or calcium-rich foods',
                    'Consider calcium supplementation with vitamin D',
                    'Include weight-bearing exercise',
                    'Ensure adequate magnesium intake'
                ]
            },
            'magnesium': {
                'high_risks': ['Diarrhea', 'Muscle weakness', 'Low blood pressure'],
                'high_recommendations': [
                    'Reduce magnesium supplementation',
                    'Monitor kidney function',
                    'Consult physician'
                ],
                'low_risks': ['Muscle cramps', 'Irregular heartbeat', 'Osteoporosis', 'Migraines'],
                'low_recommendations': [
                    'Include magnesium-rich foods (nuts, seeds, leafy greens)',
                    'Consider magnesium supplementation (200-400mg)',
                    'Take with calcium for bone health',
                    'Choose magnesium glycinate for better absorption'
                ]
            },
            'zinc': {
                'high_risks': ['Copper deficiency', 'Immune suppression', 'Nausea'],
                'high_recommendations': [
                    'Reduce zinc supplementation',
                    'Monitor copper levels',
                    'Take with food to reduce nausea'
                ],
                'low_risks': ['Immune dysfunction', 'Poor wound healing', 'Hair loss', 'Taste changes'],
                'low_recommendations': [
                    'Include zinc-rich foods (oysters, beef, pumpkin seeds)',
                    'Consider zinc supplementation (8-15mg)',
                    'Take on empty stomach if tolerated',
                    'Balance with copper intake'
                ]
            },
            'copper': {
                'high_risks': ['Wilson disease', 'Liver damage', 'Neurological problems'],
                'high_recommendations': [
                    'Consult physician immediately',
                    'Avoid copper supplements',
                    'Monitor liver function',
                    'Consider chelation therapy'
                ],
                'low_risks': ['Anemia', 'Bone problems', 'Cardiovascular issues'],
                'low_recommendations': [
                    'Include copper-rich foods (shellfish, nuts, chocolate)',
                    'Balance zinc and copper intake',
                    'Monitor iron status'
                ]
            },
            
            # Electrolytes
            'sodium': {
                'high_risks': ['Hypertension', 'Cardiovascular disease', 'Kidney disease'],
                'high_recommendations': [
                    'Reduce sodium intake (<2300mg/day)',
                    'Increase potassium-rich foods',
                    'Monitor blood pressure',
                    'Limit processed foods'
                ],
                'low_risks': ['Muscle cramps', 'Fatigue', 'Confusion'],
                'low_recommendations': [
                    'Increase fluid intake if dehydrated',
                    'Consult physician about underlying causes',
                    'Monitor medication effects'
                ]
            },
            'potassium': {
                'high_risks': ['Cardiac arrhythmias', 'Muscle weakness'],
                'high_recommendations': [
                    'Consult physician immediately',
                    'Monitor heart rhythm',
                    'Review medications',
                    'Reduce potassium supplements'
                ],
                'low_risks': ['Muscle weakness', 'Fatigue', 'Irregular heartbeat', 'High blood pressure'],
                'low_recommendations': [
                    'Increase potassium-rich foods (bananas, potatoes, spinach)',
                    'Consider potassium supplementation under medical supervision',
                    'Monitor blood pressure',
                    'Reduce sodium intake'
                ]
            },
            
            # Functional Markers
            'homocysteine': {
                'high_risks': ['Cardiovascular disease', 'Stroke', 'Dementia'],
                'high_recommendations': [
                    'Increase B vitamins (B6, B12, folate)',
                    'Consider B-complex supplementation',
                    'Reduce methionine-rich foods temporarily',
                    'Increase physical activity'
                ],
                'low_risks': ['Usually not concerning'],
                'low_recommendations': [
                    'Maintain adequate B vitamin intake'
                ]
            },
            
            # Proteins
            'albumin': {
                'high_risks': ['Dehydration'],
                'high_recommendations': [
                    'Increase fluid intake',
                    'Monitor kidney function'
                ],
                'low_risks': ['Malnutrition', 'Liver disease', 'Kidney disease', 'Inflammation'],
                'low_recommendations': [
                    'Increase protein intake',
                    'Include complete proteins (eggs, fish, meat)',
                    'Consider protein supplementation',
                    'Address underlying conditions'
                ]
            }
        }
    
    def _load_or_create_training_data(self) -> Dict:
        """Load existing training data or create new patterns"""
        training_file = 'medical_training_data.pkl'
        if os.path.exists(training_file):
            with open(training_file, 'rb') as f:
                return pickle.load(f)
        else:
            # Create initial training data
            training_data = {
                'pattern_weights': {},
                'confidence_scores': {},
                'successful_extractions': 0,
                'total_attempts': 0
            }
            self._save_training_data(training_data)
            return training_data
    
    def _save_training_data(self, data: Dict):
        """Save training data to file"""
        with open('medical_training_data.pkl', 'wb') as f:
            pickle.dump(data, f)
    
    def extract_lab_values(self, text: str) -> List[LabValue]:
        """Extract lab values using ML-enhanced pattern matching"""
        text = text.lower()
        extracted_values = []
        
        for test_name, patterns in self.lab_patterns.items():
            best_match = None
            best_confidence = 0.0
            
            for pattern in patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE | re.DOTALL)
                for match in matches:
                    try:
                        value = float(match.group(1))
                        unit = match.group(2) if len(match.groups()) > 1 else self._get_default_unit(test_name)
                        
                        # Calculate confidence based on pattern specificity and context
                        confidence = self._calculate_confidence(pattern, match, text)
                        
                        if confidence > best_confidence:
                            best_confidence = confidence
                            best_match = {
                                'value': value,
                                'unit': unit,
                                'confidence': confidence
                            }
                    except (ValueError, IndexError):
                        continue
            
            if best_match and best_confidence > 0.6:  # Minimum confidence threshold
                ref_range = self.reference_ranges.get(test_name, {})
                status = self._determine_status(best_match['value'], ref_range)
                
                extracted_values.append(LabValue(
                    test_name=test_name,
                    value=best_match['value'],
                    unit=best_match['unit'],
                    reference_range=self._format_reference_range(ref_range),
                    status=status,
                    confidence=best_confidence
                ))
        
        # Update training data
        self.trained_patterns['total_attempts'] += 1
        if extracted_values:
            self.trained_patterns['successful_extractions'] += 1
        self._save_training_data(self.trained_patterns)
        
        return extracted_values
    
    def _calculate_confidence(self, pattern: str, match, text: str) -> float:
        """Calculate confidence score for a pattern match"""
        base_confidence = 0.7
        
        # Boost confidence for more specific patterns
        if 'serum' in pattern or 'total' in pattern:
            base_confidence += 0.1
        
        # Check context around the match
        start, end = match.span()
        context_before = text[max(0, start-50):start]
        context_after = text[end:end+50]
        
        # Boost confidence if surrounded by medical context
        medical_keywords = ['test', 'result', 'level', 'value', 'normal', 'range']
        context_score = sum(1 for keyword in medical_keywords 
                          if keyword in context_before + context_after) * 0.05
        
        return min(1.0, base_confidence + context_score)
    
    def _get_default_unit(self, test_name: str) -> str:
        """Get default unit for a test"""
        return self.reference_ranges.get(test_name, {}).get('unit', '')
    
    def _determine_status(self, value: float, ref_range: Dict) -> str:
        """Determine if value is normal, high, or low"""
        if not ref_range or 'normal' not in ref_range:
            return 'unknown'
        
        min_val, max_val = ref_range['normal']
        if value < min_val:
            return 'low'
        elif value > max_val:
            return 'high'
        else:
            return 'normal'
    
    def _format_reference_range(self, ref_range: Dict) -> str:
        """Format reference range as string"""
        if not ref_range or 'normal' not in ref_range:
            return ''
        
        min_val, max_val = ref_range['normal']
        unit = ref_range.get('unit', '')
        return f"{min_val}-{max_val} {unit}"
    
    def generate_medical_insights(self, lab_values: List[LabValue]) -> List[MedicalInsight]:
        """Generate comprehensive medical insights with ML-enhanced analysis"""
        insights = []
        
        for lab_value in lab_values:
            ref_range = self.reference_ranges.get(lab_value.test_name, {})
            medical_info = self.medical_knowledge.get(lab_value.test_name, {})
            
            if not ref_range:
                continue
            
            # Determine severity
            severity = self._calculate_severity(lab_value.value, ref_range)
            
            # Generate message
            message = self._generate_message(lab_value, ref_range, severity)
            
            # Get recommendations and risk factors
            recommendations = self._get_recommendations(lab_value.status, medical_info)
            risk_factors = self._get_risk_factors(lab_value.status, medical_info)
            
            insights.append(MedicalInsight(
                test_name=ref_range.get('name', lab_value.test_name),
                value=lab_value.value,
                unit=lab_value.unit,
                status=lab_value.status,
                severity=severity,
                message=message,
                recommendations=recommendations,
                risk_factors=risk_factors,
                confidence=lab_value.confidence
            ))
        
        return insights
    
    def _calculate_severity(self, value: float, ref_range: Dict) -> str:
        """Calculate severity of abnormal values"""
        if 'normal' not in ref_range:
            return 'unknown'
        
        min_val, max_val = ref_range['normal']
        range_size = max_val - min_val
        
        if value < min_val:
            deviation = (min_val - value) / range_size
            if deviation > 0.5:
                return 'severe'
            elif deviation > 0.2:
                return 'moderate'
            else:
                return 'mild'
        elif value > max_val:
            deviation = (value - max_val) / range_size
            if deviation > 0.5:
                return 'severe'
            elif deviation > 0.2:
                return 'moderate'
            else:
                return 'mild'
        else:
            return 'normal'
    
    def _generate_message(self, lab_value: LabValue, ref_range: Dict, severity: str) -> str:
        """Generate descriptive message for the lab value"""
        test_name = ref_range.get('name', lab_value.test_name)
        
        if lab_value.status == 'normal':
            return f"Normal {test_name}"
        elif lab_value.status == 'high':
            severity_text = f"{severity.capitalize()} " if severity != 'normal' else ""
            return f"{severity_text}High {test_name}"
        elif lab_value.status == 'low':
            severity_text = f"{severity.capitalize()} " if severity != 'normal' else ""
            return f"{severity_text}Low {test_name}"
        else:
            return f"Unknown {test_name}"
    
    def _get_recommendations(self, status: str, medical_info: Dict) -> List[str]:
        """Get medical recommendations based on status"""
        if status == 'high':
            return medical_info.get('high_recommendations', ['Consult with your healthcare provider'])
        elif status == 'low':
            return medical_info.get('low_recommendations', ['Consult with your healthcare provider'])
        else:
            return ['Continue current health practices']
    
    def _get_risk_factors(self, status: str, medical_info: Dict) -> List[str]:
        """Get risk factors based on status"""
        if status == 'high':
            return medical_info.get('high_risks', [])
        elif status == 'low':
            return medical_info.get('low_risks', [])
        else:
            return []
    
    def analyze_report(self, content: bytes) -> Dict:
        """Main analysis function - extract values and generate insights with advanced PDF reading"""
        try:
            # Use advanced PDF reader to extract text
            extraction_result = extract_text_from_medical_file(content)
            
            if not extraction_result['success']:
                return {
                    'success': False,
                    'error': f"Unable to extract text from file: {extraction_result.get('error', 'Unknown error')}",
                    'values': [],
                    'insights': [],
                    'extraction_info': extraction_result
                }
            
            text = extraction_result['text']
            if not text.strip():
                return {
                    'success': False,
                    'error': 'No readable text found in the file',
                    'values': [],
                    'insights': [],
                    'extraction_info': extraction_result
                }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'File processing error: {str(e)}',
                'values': [],
                'insights': [],
                'extraction_info': {'success': False, 'error': str(e)}
            }
        
        # Extract lab values from the text
        lab_values = self.extract_lab_values(text)
        
        if not lab_values:
            return {
                'success': False,
                'error': 'No lab values could be extracted from this report',
                'values': [],
                'insights': [],
                'extraction_info': extraction_result,
                'debug_text': text[:500] + "..." if len(text) > 500 else text  # First 500 chars for debugging
            }
        
        # Generate medical insights
        insights = self.generate_medical_insights(lab_values)
        
        # Calculate overall statistics
        normal_count = sum(1 for insight in insights if insight.status == 'normal')
        abnormal_count = len(insights) - normal_count
        
        # Generate summary
        if abnormal_count == 0:
            summary = f"✅ All {len(insights)} test results are within normal ranges"
        else:
            summary = f"⚠️ {abnormal_count} out of {len(insights)} tests show abnormal values"
        
        return {
            'success': True,
            'values': [
                {
                    'test_name': lv.test_name,
                    'value': lv.value,
                    'unit': lv.unit,
                    'reference_range': lv.reference_range,
                    'status': lv.status,
                    'confidence': lv.confidence
                }
                for lv in lab_values
            ],
            'insights': {
                'insights': [
                    {
                        'test_name': insight.test_name,
                        'value': insight.value,
                        'unit': insight.unit,
                        'status': insight.status,
                        'severity': insight.severity,
                        'message': insight.message,
                        'icon': '✅' if insight.status == 'normal' else '🔺' if insight.status == 'high' else '🔽',
                        'color': 'green' if insight.status == 'normal' else 'red' if insight.status == 'high' else 'blue',
                        'description': f"Your {insight.test_name} level ({insight.value} {insight.unit}) is {'within' if insight.status == 'normal' else 'outside'} the normal range",
                        'reference_range': self._format_reference_range(self.reference_ranges.get(lab_values[insights.index(insight)].test_name, {})),
                        'confidence': insight.confidence
                    }
                    for insight in insights
                ],
                'summary': summary,
                'recommendations': list(set([rec for insight in insights for rec in insight.recommendations]))[:5],
                'risk_factors': list(set([risk for insight in insights for risk in insight.risk_factors])),
                'total_tests': len(insights),
                'normal_tests': normal_count,
                'abnormal_tests': abnormal_count,
                'confidence_score': np.mean([lv.confidence for lv in lab_values]) if lab_values else 0.0
            },
            'extraction_info': extraction_result
        }

# Global analyzer instance
medical_analyzer = MedicalLabAnalyzer()

def analyze_medical_report(content: bytes) -> Dict:
    """Main function to analyze medical reports"""
    return medical_analyzer.analyze_report(content)

if __name__ == "__main__":
    # Test the analyzer
    test_report = """
    COMPREHENSIVE METABOLIC PANEL
    
    Glucose: 95 mg/dL
    Hemoglobin: 14.2 g/dL
    Total Cholesterol: 180 mg/dL
    HDL Cholesterol: 55 mg/dL
    LDL Cholesterol: 110 mg/dL
    Triglycerides: 120 mg/dL
    ALT: 25 U/L
    AST: 22 U/L
    Creatinine: 0.9 mg/dL
    BUN: 15 mg/dL
    TSH: 2.1 mIU/L
    Vitamin D: 35 ng/mL
    Iron: 103 mcg/dL
    TIBC: 352 mcg/dL
    Transferrin Saturation: 29.26%
    """.encode('utf-8')
    
    result = analyze_medical_report(test_report)
    print(json.dumps(result, indent=2))