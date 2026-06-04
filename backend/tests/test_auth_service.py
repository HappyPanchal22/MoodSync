"""
tests/test_auth_service.py - Unit tests for authentication logic.

UNIT TESTS: password hashing and JWT functions in isolation.
No database. We create the hash right in the test and verify against it.
"""

from app.services.auth_service import AuthService


def test_password_hash_is_different_from_plain():
    """Hashing must NOT return the plain password — it must be transformed."""
    plain = "my_secret_password"
    hashed = AuthService.hash_password(plain)
    assert hashed != plain, "Hash must differ from plain password"
    assert len(hashed) > 20, "bcrypt hashes are long strings"


def test_correct_password_verifies():
    """The correct password must verify against its own hash."""
    plain = "correct_password123"
    hashed = AuthService.hash_password(plain)
    assert AuthService.verify_password(plain, hashed) is True


def test_wrong_password_fails():
    """A wrong password must NOT verify against the hash."""
    hashed = AuthService.hash_password("correct_password")
    assert AuthService.verify_password("wrong_password", hashed) is False


def test_same_password_different_hashes():
    """
    Hashing the same password twice gives DIFFERENT hashes.
    This is because bcrypt adds a random salt each time.
    Both still verify correctly — that's the magic of embedded salts.
    """
    plain = "same_password"
    hash1 = AuthService.hash_password(plain)
    hash2 = AuthService.hash_password(plain)
    assert hash1 != hash2, "Salts should make hashes unique"
    assert AuthService.verify_password(plain, hash1)
    assert AuthService.verify_password(plain, hash2)


def test_jwt_token_creation_and_decode():
    """A created token should decode back to the original user ID."""
    user_id = "test-user-uuid-1234"
    token = AuthService.create_access_token(user_id)
    assert isinstance(token, str)
    assert len(token) > 20, "JWT should be a long string"

    decoded_id = AuthService.decode_access_token(token)
    assert decoded_id == user_id, "Decoded ID must match original"


def test_invalid_token_returns_none():
    """A garbage token should decode to None, not crash."""
    result = AuthService.decode_access_token("not.a.real.token")
    assert result is None
