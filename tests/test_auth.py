import pytest
from datetime import datetime, timedelta
from app.core.security import security


class TestPasswordHashing:
    """Test password hashing and verification."""
    
    def test_hash_password(self):
        """Test password hashing.""" 
        password = "test_password_123"
        hashed = security.hash_password(password)
        
        assert hashed != password
        assert len(hashed) > 50  # bcrypt hashes are long
        assert hashed.startswith("$2b$")  # bcrypt prefix
    
    def test_verify_password_success(self):
        """Test successful password verification."""
        password = "test_password_123"
        hashed = security.hash_password(password)
        
        assert security.verify_password(password, hashed) is True
    
    def test_verify_password_failure(self):
        """Test failed password verification."""
        password = "test_password_123"
        wrong_password = "wrong_password"
        hashed = security.hash_password(password)
        
        assert security.verify_password(wrong_password, hashed) is False
    
    def test_same_password_different_hashes(self):
        """Test that same password produces different hashes (salt)."""
        password = "test_password_123"
        hash1 = security.hash_password(password)
        hash2 = security.hash_password(password)
        
        assert hash1 != hash2
        assert security.verify_password(password, hash1) is True
        assert security.verify_password(password, hash2) is True


class TestJWTTokens:
    """Test JWT token creation and verification."""
    
    def test_create_access_token(self):
        """Test access token creation."""
        data = {"sub": "user123", "email": "test@example.com"}
        token = security.create_access_token(data)
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token.split('.')) == 3  # JWT has 3 parts
    
    def test_create_refresh_token(self):
        """Test refresh token creation."""
        data = {"sub": "user123"}
        token = security.create_refresh_token(data)
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token.split('.')) == 3  # JWT has 3 parts
    
    def test_verify_access_token_success(self):
        """Test successful access token verification."""
        data = {"sub": "user123", "email": "test@example.com"}
        token = security.create_access_token(data)
        
        payload = security.verify_token(token, token_type="access")
        
        assert payload is not None
        assert payload["sub"] == "user123"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"
        assert "exp" in payload
        assert "iat" in payload
    
    def test_verify_refresh_token_success(self):
        """Test successful refresh token verification."""
        data = {"sub": "user123"}
        token = security.create_refresh_token(data)
        
        payload = security.verify_token(token, token_type="refresh")
        
        assert payload is not None
        assert payload["sub"] == "user123"
        assert payload["type"] == "refresh"
    
    def test_verify_token_wrong_type(self):
        """Test token verification with wrong type."""
        data = {"sub": "user123"}
        access_token = security.create_access_token(data)
        
        # Try to verify access token as refresh token
        payload = security.verify_token(access_token, token_type="refresh")
        assert payload is None
    
    def test_verify_invalid_token(self):
        """Test verification of invalid token."""
        invalid_token = "invalid.jwt.token"
        payload = security.verify_token(invalid_token)
        assert payload is None
    
    def test_verify_expired_token(self):
        """Test verification of expired token."""
        data = {"sub": "user123"}
        # Create token that expires immediately
        expired_delta = timedelta(seconds=-1)
        token = security.create_access_token(data, expires_delta=expired_delta)
        
        payload = security.verify_token(token)
        assert payload is None
    
    def test_token_expiration_times(self):
        """Test that tokens have correct expiration times."""
        data = {"sub": "user123"}
        
        access_token = security.create_access_token(data)
        refresh_token = security.create_refresh_token(data)
        
        access_payload = security.verify_token(access_token, "access")
        refresh_payload = security.verify_token(refresh_token, "refresh")
        
        # Access token should expire sooner than refresh token
        assert access_payload["exp"] < refresh_payload["exp"]


class TestPasswordValidation:
    """Test password strength validation."""
    
    def test_valid_strong_password(self):
        """Test validation of strong password."""
        strong_password = "StrongPass123!"
        is_valid, errors = security.validate_password_strength(strong_password)
        
        assert is_valid is True
        assert len(errors) == 0
    
    def test_password_too_short(self):
        """Test password too short."""
        short_password = "Pass1!"
        is_valid, errors = security.validate_password_strength(short_password)
        
        assert is_valid is False
        assert "at least 8 characters" in errors[0]
    
    def test_password_insufficient_character_types(self):
        """Test password with insufficient character types."""
        password = "password"  # Only lowercase letters
        is_valid, errors = security.validate_password_strength(password)
        
        assert is_valid is False
        assert any("at least 2 of" in error for error in errors)
    
    def test_password_with_two_character_types_valid(self):
        """Test password with exactly 2 character types is valid."""
        password = "test1234"  # lowercase + digits
        is_valid, errors = security.validate_password_strength(password)
        
        assert is_valid is True
        assert len(errors) == 0
    
    def test_password_with_uppercase_and_special_valid(self):
        """Test password with uppercase and special characters is valid."""
        password = "Password!"  # uppercase + special characters
        is_valid, errors = security.validate_password_strength(password)
        
        assert is_valid is True
        assert len(errors) == 0
    
    def test_common_weak_password(self):
        """Test rejection of common weak passwords."""
        weak_passwords = ["12345678", "password", "password123"]
        
        for weak_password in weak_passwords:
            is_valid, errors = security.validate_password_strength(weak_password)
            assert is_valid is False
            assert any("common" in error.lower() for error in errors)
    
    def test_password_multiple_errors(self):
        """Test password with multiple validation errors."""
        weak_password = "pass"  # too short, only lowercase letters
        is_valid, errors = security.validate_password_strength(weak_password)
        
        assert is_valid is False
        assert len(errors) >= 2  # Should have multiple errors (length + character types)


class TestSecurityUtilities:
    """Test security utility functions."""
    
    def test_generate_secure_token(self):
        """Test secure token generation."""
        token1 = security.generate_secure_token()
        token2 = security.generate_secure_token()
        
        assert token1 != token2  # Should be random
        assert len(token1) > 20  # Should be reasonably long
        assert isinstance(token1, str)
    
    def test_generate_secure_token_custom_length(self):
        """Test secure token generation with custom length."""
        token = security.generate_secure_token(length=16)
        
        # URL-safe base64 encoding adds some length variation
        assert len(token) >= 16
        assert isinstance(token, str)