"""
Advanced PDF Reader with OCR capabilities for medical reports
Handles both text-based PDFs and scanned image PDFs
"""

import PyPDF2
import pdfplumber
import pytesseract
from PIL import Image
import pdf2image
import io
import os
import tempfile
from typing import Optional, List, Dict
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedPDFReader:
    def __init__(self):
        # Try to set Tesseract path for Windows
        self.tesseract_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            r"C:\Users\HP\AppData\Local\Tesseract-OCR\tesseract.exe",
            "tesseract"  # Default path
        ]
        self._setup_tesseract()
    
    def _setup_tesseract(self):
        """Setup Tesseract OCR path"""
        for path in self.tesseract_paths:
            if os.path.exists(path) or path == "tesseract":
                try:
                    pytesseract.pytesseract.tesseract_cmd = path
                    # Test if it works
                    test_image = Image.new('RGB', (100, 30), color='white')
                    pytesseract.image_to_string(test_image)
                    logger.info(f"Tesseract configured at: {path}")
                    return
                except Exception as e:
                    logger.warning(f"Tesseract path {path} failed: {e}")
                    continue
        
        logger.warning("Tesseract OCR not found. OCR functionality will be limited.")
    
    def extract_text_from_pdf(self, pdf_content: bytes) -> str:
        """
        Extract text from PDF using multiple methods
        1. Try pdfplumber (best for text-based PDFs)
        2. Try PyPDF2 (fallback for text-based PDFs)
        3. Try OCR (for scanned/image PDFs)
        """
        extracted_text = ""
        
        # Method 1: pdfplumber (most reliable for text-based PDFs)
        try:
            extracted_text = self._extract_with_pdfplumber(pdf_content)
            if extracted_text.strip():
                logger.info("Successfully extracted text using pdfplumber")
                return extracted_text
        except Exception as e:
            logger.warning(f"pdfplumber extraction failed: {e}")
        
        # Method 2: PyPDF2 (fallback)
        try:
            extracted_text = self._extract_with_pypdf2(pdf_content)
            if extracted_text.strip():
                logger.info("Successfully extracted text using PyPDF2")
                return extracted_text
        except Exception as e:
            logger.warning(f"PyPDF2 extraction failed: {e}")
        
        # Method 3: OCR (for scanned PDFs)
        try:
            extracted_text = self._extract_with_ocr(pdf_content)
            if extracted_text.strip():
                logger.info("Successfully extracted text using OCR")
                return extracted_text
        except Exception as e:
            logger.warning(f"OCR extraction failed: {e}")
        
        # Method 4: Try to decode as plain text (fallback for text files)
        try:
            text_content = pdf_content.decode('utf-8', errors='ignore')
            if text_content.strip():
                logger.info("Successfully decoded as plain text")
                return text_content
        except Exception as e:
            logger.warning(f"Plain text decoding failed: {e}")
        
        logger.error("All PDF extraction methods failed")
        return ""
    
    def _extract_with_pdfplumber(self, pdf_content: bytes) -> str:
        """Extract text using pdfplumber"""
        text = ""
        with io.BytesIO(pdf_content) as pdf_file:
            with pdfplumber.open(pdf_file) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        return text
    
    def _extract_with_pypdf2(self, pdf_content: bytes) -> str:
        """Extract text using PyPDF2"""
        text = ""
        with io.BytesIO(pdf_content) as pdf_file:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text
    
    def _extract_with_ocr(self, pdf_content: bytes) -> str:
        """Extract text using OCR (for scanned PDFs)"""
        try:
            # Convert PDF to images
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as temp_pdf:
                temp_pdf.write(pdf_content)
                temp_pdf_path = temp_pdf.name
            
            try:
                # Convert PDF pages to images
                images = pdf2image.convert_from_path(temp_pdf_path, dpi=300)
                
                text = ""
                for i, image in enumerate(images):
                    logger.info(f"Processing page {i+1} with OCR...")
                    
                    # Use OCR to extract text
                    page_text = pytesseract.image_to_string(
                        image, 
                        config='--psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,:/()-%+ '
                    )
                    text += page_text + "\n"
                
                return text
            
            finally:
                # Clean up temporary file
                if os.path.exists(temp_pdf_path):
                    os.unlink(temp_pdf_path)
        
        except Exception as e:
            logger.error(f"OCR processing failed: {e}")
            return ""
    
    def is_pdf_file(self, content: bytes) -> bool:
        """Check if content is a PDF file"""
        return content.startswith(b'%PDF')
    
    def extract_medical_data(self, content: bytes) -> Dict:
        """
        Main method to extract medical data from any file type
        Returns structured data with extracted text and metadata
        """
        result = {
            'success': False,
            'text': '',
            'file_type': 'unknown',
            'extraction_method': 'none',
            'page_count': 0,
            'confidence': 0.0
        }
        
        try:
            # Determine file type
            if self.is_pdf_file(content):
                result['file_type'] = 'pdf'
                extracted_text = self.extract_text_from_pdf(content)
            else:
                # Try as plain text
                result['file_type'] = 'text'
                extracted_text = content.decode('utf-8', errors='ignore')
                result['extraction_method'] = 'text_decode'
            
            if extracted_text.strip():
                result['success'] = True
                result['text'] = extracted_text
                result['confidence'] = self._calculate_text_confidence(extracted_text)
                
                # Count pages (approximate for text files)
                if result['file_type'] == 'pdf':
                    result['page_count'] = max(1, extracted_text.count('\f') + 1)
                else:
                    result['page_count'] = 1
            
        except Exception as e:
            logger.error(f"Medical data extraction failed: {e}")
            result['error'] = str(e)
        
        return result
    
    def _calculate_text_confidence(self, text: str) -> float:
        """Calculate confidence score for extracted text"""
        if not text.strip():
            return 0.0
        
        # Basic confidence metrics
        confidence = 0.5  # Base confidence
        
        # Check for medical keywords
        medical_keywords = [
            'patient', 'test', 'result', 'normal', 'high', 'low', 'range',
            'glucose', 'hemoglobin', 'cholesterol', 'creatinine', 'bun',
            'mg/dl', 'g/dl', 'u/l', 'miu/l', 'ng/ml', 'pg/ml',
            'laboratory', 'lab', 'report', 'analysis', 'blood', 'serum'
        ]
        
        text_lower = text.lower()
        keyword_count = sum(1 for keyword in medical_keywords if keyword in text_lower)
        confidence += min(0.4, keyword_count * 0.05)  # Up to 0.4 boost
        
        # Check for numeric values (lab results)
        import re
        numeric_patterns = re.findall(r'\d+\.?\d*\s*(?:mg/dl|g/dl|u/l|miu/l|ng/ml|pg/ml|%)', text_lower)
        confidence += min(0.3, len(numeric_patterns) * 0.02)  # Up to 0.3 boost
        
        # Penalize very short text
        if len(text.strip()) < 100:
            confidence *= 0.7
        
        return min(1.0, confidence)

# Global PDF reader instance
pdf_reader = AdvancedPDFReader()

def extract_text_from_medical_file(content: bytes) -> Dict:
    """Main function to extract text from medical files"""
    return pdf_reader.extract_medical_data(content)

if __name__ == "__main__":
    # Test the PDF reader
    test_content = """
    LABORATORY REPORT
    Patient: John Doe
    
    Glucose: 95 mg/dL (Normal: 70-100)
    Hemoglobin: 14.2 g/dL (Normal: 12-16)
    Cholesterol: 180 mg/dL (Normal: <200)
    """.encode('utf-8')
    
    result = extract_text_from_medical_file(test_content)
    print(f"Extraction result: {result}")