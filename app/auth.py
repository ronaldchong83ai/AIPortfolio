from fastapi import Request, Response, Depends
from sqlalchemy.orm import Session
from app.models import User, get_db
import time
import hashlib

SESSION_COOKIE_NAME = "portfolio_session"


def create_session(telegram_id: str, db: Session) -> str:
    """Create a signed session cookie value from telegram_id."""
    # Find or create user
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        user = User(telegram_id=telegram_id)
        db.add(user)
        db.commit()
        db.refresh(user)

    # Sign the telegram_id with a simple hash
    signed = hashlib.sha256(f"{telegram_id}:portfolio_secret_2026".encode()).hexdigest()[:16]
    return f"{telegram_id}:{signed}"


def verify_session(cookie_value: str) -> str | None:
    """Verify and extract telegram_id from session cookie."""
    if not cookie_value or ":" not in cookie_value:
        return None
    parts = cookie_value.split(":", 1)
    if len(parts) != 2:
        return None
    telegram_id, sig = parts
    expected_sig = hashlib.sha256(f"{telegram_id}:portfolio_secret_2026".encode()).hexdigest()[:16]
    if sig == expected_sig:
        return telegram_id
    return None


def get_user_from_request(request: Request, db: Session) -> User | None:
    """Get the current user from the signed session cookie."""
    cookie_value = request.cookies.get(SESSION_COOKIE_NAME)
    if not cookie_value:
        return None

    telegram_id = verify_session(cookie_value)
    if not telegram_id:
        return None

    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    return user


def create_login_response(token: str) -> Response:
    """Create a response with the session cookie set."""
    response = Response(status_code=302)
    response.headers["Location"] = "/"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=86400 * 30,  # 30 days
        samesite="lax"
    )
    return response


def create_logout_response() -> Response:
    """Create a response that clears the session cookie."""
    response = Response(status_code=302)
    response.headers["Location"] = "/login"
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return response
