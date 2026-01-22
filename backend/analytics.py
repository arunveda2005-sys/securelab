import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session
from typing import List, Dict, Tuple
from datetime import datetime, timedelta

from models import LabValue, User
from schemas import TrendAnalysis, PatientSummary

class LabAnalytics:
    """Privacy-preserving lab analytics engine"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def analyze_patient_trends(self, patient_id: int, test_name: str, days: int = 90) -> TrendAnalysis:
        """Analyze trends for a specific test over time"""
        
        # Get recent lab values
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        values = self.db.query(LabValue).filter(
            LabValue.patient_id == patient_id,
            LabValue.test_name == test_name,
            LabValue.test_date >= cutoff_date
        ).order_by(LabValue.test_date).all()
        
        if len(values) < 2:
            return TrendAnalysis(
                trend="insufficient_data",
                anomaly_detected=False,
                recommended_followup=[]
            )
        
        # Extract values and dates
        test_values = [v.value for v in values]
        dates = [(v.test_date - values[0].test_date).days for v in values]
        
        # Calculate trend (linear regression slope)
        if len(test_values) >= 3:
            slope = np.polyfit(dates, test_values, 1)[0]
            
            # Determine trend direction
            if abs(slope) < 0.1:  # Threshold for stability
                trend = "stable"
            elif slope > 0:
                trend = "increasing"
            else:
                trend = "decreasing"
        else:
            trend = "stable"
        
        # Anomaly detection using z-score
        if len(test_values) >= 3:
            z_scores = np.abs((test_values - np.mean(test_values)) / np.std(test_values))
            anomaly_detected = any(z > 2.5 for z in z_scores)  # 2.5 sigma threshold
        else:
            anomaly_detected = False
        
        # Generate recommendations based on test type and trend
        recommendations = self._generate_recommendations(test_name, trend, anomaly_detected)
        
        return TrendAnalysis(
            trend=trend,
            anomaly_detected=anomaly_detected,
            recommended_followup=recommendations
        )
    
    def _generate_recommendations(self, test_name: str, trend: str, anomaly: bool) -> List[str]:
        """Generate clinical recommendations (rule-based, explainable)"""
        recommendations = []
        
        # Test-specific recommendations
        if test_name.lower() in ["glucose", "blood_glucose"]:
            if trend == "increasing" or anomaly:
                recommendations.extend(["HbA1c", "Endocrinology consult"])
        
        elif test_name.lower() in ["cholesterol", "ldl", "hdl"]:
            if trend == "increasing" or anomaly:
                recommendations.extend(["Lipid panel", "Cardiology consult"])
        
        elif test_name.lower() in ["creatinine", "bun"]:
            if trend == "increasing" or anomaly:
                recommendations.extend(["Nephrology consult", "Urinalysis"])
        
        elif test_name.lower() in ["alt", "ast", "liver_enzymes"]:
            if trend == "increasing" or anomaly:
                recommendations.extend(["Hepatology consult", "Hepatitis panel"])
        
        # General recommendations
        if anomaly:
            recommendations.append("Repeat test in 1-2 weeks")
        
        if trend in ["increasing", "decreasing"] and not anomaly:
            recommendations.append("Monitor trend")
        
        return recommendations
    
    def get_patient_summary(self, patient_id: int) -> PatientSummary:
        """Get privacy-preserving patient summary"""
        
        # Get recent tests (last 30 days)
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        recent_tests = self.db.query(LabValue.test_name).filter(
            LabValue.patient_id == patient_id,
            LabValue.test_date >= cutoff_date
        ).distinct().all()
        
        recent_test_names = [test[0] for test in recent_tests]
        
        # Generate risk flags
        risk_flags = []
        for test_name in recent_test_names:
            trend_analysis = self.analyze_patient_trends(patient_id, test_name)
            if trend_analysis.anomaly_detected:
                risk_flags.append(f"{test_name}: anomaly detected")
            elif trend_analysis.trend in ["increasing", "decreasing"]:
                risk_flags.append(f"{test_name}: {trend_analysis.trend} trend")
        
        # Overall trend analysis (using most recent test)
        if recent_test_names:
            overall_trend = self.analyze_patient_trends(patient_id, recent_test_names[0])
        else:
            overall_trend = TrendAnalysis(
                trend="no_data",
                anomaly_detected=False,
                recommended_followup=[]
            )
        
        return PatientSummary(
            patient_id=patient_id,
            recent_tests=recent_test_names,
            risk_flags=risk_flags,
            trend_analysis=overall_trend
        )
    
    def find_similar_patients(self, patient_id: int, limit: int = 5) -> List[Dict]:
        """Find patients with similar lab patterns (privacy-preserving)"""
        
        # Get all patients with lab data
        patients_with_labs = self.db.query(LabValue.patient_id).distinct().all()
        patient_ids = [p[0] for p in patients_with_labs if p[0] != patient_id]
        
        if not patient_ids:
            return []
        
        # Create feature vectors for each patient (normalized lab trends)
        target_vector = self._create_patient_vector(patient_id)
        if target_vector is None:
            return []
        
        similarities = []
        for pid in patient_ids:
            patient_vector = self._create_patient_vector(pid)
            if patient_vector is not None:
                # Calculate cosine similarity
                similarity = cosine_similarity([target_vector], [patient_vector])[0][0]
                similarities.append((pid, similarity))
        
        # Sort by similarity and return top matches
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Return anonymized results (no patient identifiers)
        results = []
        for i, (pid, sim) in enumerate(similarities[:limit]):
            # Get common follow-up tests for similar patients
            common_tests = self._get_common_followup_tests(pid)
            results.append({
                "similarity_rank": i + 1,
                "similarity_score": round(sim, 3),
                "common_followup_tests": common_tests
            })
        
        return results
    
    def _create_patient_vector(self, patient_id: int) -> np.ndarray:
        """Create normalized feature vector for patient"""
        
        # Get last 90 days of lab data
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        lab_values = self.db.query(LabValue).filter(
            LabValue.patient_id == patient_id,
            LabValue.test_date >= cutoff_date
        ).all()
        
        if not lab_values:
            return None
        
        # Create feature vector based on test trends
        test_trends = {}
        for test_name in set(lv.test_name for lv in lab_values):
            test_values = [lv.value for lv in lab_values if lv.test_name == test_name]
            if len(test_values) >= 2:
                # Calculate trend slope
                dates = list(range(len(test_values)))
                slope = np.polyfit(dates, test_values, 1)[0]
                test_trends[test_name] = slope
        
        if not test_trends:
            return None
        
        # Convert to standardized vector
        common_tests = ["glucose", "cholesterol", "creatinine", "alt", "ast"]
        vector = []
        for test in common_tests:
            vector.append(test_trends.get(test, 0))
        
        # Normalize
        scaler = StandardScaler()
        return scaler.fit_transform([vector])[0]
    
    def _get_common_followup_tests(self, patient_id: int) -> List[str]:
        """Get common follow-up tests for similar patients"""
        
        # Get tests performed in last 30 days
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        recent_tests = self.db.query(LabValue.test_name).filter(
            LabValue.patient_id == patient_id,
            LabValue.test_date >= cutoff_date
        ).distinct().all()
        
        return [test[0] for test in recent_tests]