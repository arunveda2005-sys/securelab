import os
import hashlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
from dotenv import load_dotenv

load_dotenv()

def generate_key():
    """Generate a new encryption key"""
    return Fernet.generate_key()

def get_encryption_key():
    """Get encryption key from environment or generate new one"""
    key = os.getenv("ENCRYPTION_KEY")
    if not key:
        # In production, this should be properly managed
        key = generate_key()
        print(f"Generated new encryption key: {key.decode()}")
        print("Add this to your .env file as ENCRYPTION_KEY")
    else:
        key = key.encode()
    return key

def encrypt_file(file_content: bytes) -> tuple[bytes, str]:
    """
    Encrypt file content and return encrypted data with hash
    Returns: (encrypted_content, sha256_hash)
    """
    # Generate hash for integrity verification
    file_hash = hashlib.sha256(file_content).hexdigest()
    
    # Encrypt content
    key = get_encryption_key()
    fernet = Fernet(key)
    encrypted_content = fernet.encrypt(file_content)
    
    return encrypted_content, file_hash

def decrypt_file(encrypted_content: bytes) -> bytes:
    """Decrypt file content"""
    key = get_encryption_key()
    fernet = Fernet(key)
    return fernet.decrypt(encrypted_content)

def verify_file_integrity(file_content: bytes, expected_hash: str) -> bool:
    """Verify file integrity using SHA-256 hash"""
    actual_hash = hashlib.sha256(file_content).hexdigest()
    return actual_hash == expected_hash

def generate_secure_filename(original_filename: str) -> str:
    """Generate secure filename to prevent path traversal"""
    # Remove path components and generate random name
    import uuid
    extension = os.path.splitext(original_filename)[1]
    return f"{uuid.uuid4()}{extension}"