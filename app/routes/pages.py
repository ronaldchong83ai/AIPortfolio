from fastapi import APIRouter, Request, Depends, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.models import get_db, User, Portfolio, Transaction
from app.auth import (
    get_user_from_request, create_session, create_login_response,
    create_logout_response
)
from datetime import datetime
from typing import Optional
import os

router = APIRouter()
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "..", "templates"))


def no_cache_response(response):
    """Add no-cache headers to prevent browser caching."""
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    """Login page - enter Telegram ID."""
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
def login_submit(
    request: Request,
    telegram_id: str = Form(...),
    display_name: str = Form(""),
    db: Session = Depends(get_db)
):
    """Handle login form submission."""
    telegram_id = telegram_id.strip()
    if not telegram_id:
        return RedirectResponse(url="/login", status_code=303)
    
    # Find or create user
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        user = User(
            telegram_id=telegram_id,
            display_name=display_name.strip() or None
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    elif display_name.strip() and not user.display_name:
        user.display_name = display_name.strip()
        db.commit()
    
    token = create_session(telegram_id, db)
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key="portfolio_session",
        value=token,
        httponly=True,
        max_age=86400 * 30,
        samesite="lax"
    )
    return response


@router.get("/logout")
def logout():
    """Handle logout."""
    return create_logout_response()


@router.get("/", response_class=HTMLResponse)
def summary_page(
    request: Request,
    year: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """Main summary page."""
    user = get_user_from_request(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    current_year = datetime.now().year
    if year is None:
        year = current_year

    # Get user's portfolios
    portfolios = db.query(Portfolio).filter(Portfolio.user_id == user.id).all()

    response = templates.TemplateResponse("summary.html", {
        "request": request,
        "user": user,
        "current_year": current_year,
        "selected_year": year,
        "portfolios": portfolios,
    })
    return no_cache_response(response)


@router.get("/portfolio/{portfolio_id}", response_class=HTMLResponse)
def portfolio_details_page(
    request: Request,
    portfolio_id: int,
    year: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """Portfolio details page."""
    user = get_user_from_request(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    if year is None:
        year = datetime.now().year

    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user.id)
        .first()
    )
    if not portfolio:
        return RedirectResponse(url="/", status_code=303)

    # Filter transactions by selected year
    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.portfolio_id == portfolio.id,
            Transaction.date >= datetime(year, 1, 1),
            Transaction.date < datetime(year + 1, 1, 1)
        )
        .order_by(Transaction.date.desc())
        .all()
    )

    txns_list = [
        {
            "id": t.id,
            "type": t.transaction_type,
            "quantity": t.quantity,
            "price": t.price,
            "date": t.date.strftime("%Y-%m-%d") if t.date else "",
        }
        for t in transactions
    ]

    return templates.TemplateResponse("portfolio_detail.html", {
        "request": request,
        "user": user,
        "portfolio": portfolio,
        "transactions": txns_list,
        "selected_year": year,
    })
