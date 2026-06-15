from fastapi import APIRouter, Depends, Query, HTTPException, Form
from sqlalchemy.orm import Session
from app.models import get_db, Portfolio, Transaction
from app.yahoo_finance import search_tickers, get_current_price
from app.auth import get_user_from_request
from fastapi import Request
from datetime import datetime

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/search-tickers")
def api_search_tickers(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    """Search for tickers from Yahoo Finance."""
    results = search_tickers(q, max_results=10)
    return results


@router.get("/ticker-price/{ticker}")
def api_get_ticker_price(ticker: str, db: Session = Depends(get_db)):
    """Get current price for a ticker."""
    price = get_current_price(ticker)
    if price is None:
        raise HTTPException(status_code=404, detail="Could not fetch price")
    return {"ticker": ticker, "price": price}


@router.get("/portfolio-summary")
def api_portfolio_summary(
    request: Request,
    year: int = Query(...),
    db: Session = Depends(get_db)
):
    """Get portfolio summary for a specific year."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get all portfolios for the user
    portfolios = db.query(Portfolio).filter(Portfolio.user_id == user.id).all()
    
    summary = []
    total_pl = 0.0
    
    for portfolio in portfolios:
        # Get transactions for the selected year only
        year_transactions = (
            db.query(Transaction)
            .filter(
                Transaction.portfolio_id == portfolio.id,
                Transaction.date >= datetime(year, 1, 1),
                Transaction.date < datetime(year + 1, 1, 1)
            )
            .order_by(Transaction.date)
            .all()
        )

        if not year_transactions:
            # Show portfolio even with no transactions (zero state)
            current_price = get_current_price(portfolio.ticker)
            summary.append({
                "id": portfolio.id,
                "ticker": portfolio.ticker,
                "description": portfolio.ticker_description or portfolio.ticker,
                "quantity": 0,
                "total_invested": 0.0,
                "current_price": current_price,
                "current_value": 0.0,
                "profit_loss": 0.0,
            })
            continue

        # FIFO lot-based calculation for consistency with detail page
        lots = []
        total_realized_pl = 0.0
        for txn in year_transactions:
            if txn.transaction_type == "BUY":
                lots.append({
                    "quantity": txn.quantity,
                    "remaining": txn.quantity,
                    "buy_price": txn.price,
                    "cost_basis": txn.quantity * txn.price,
                })
            elif txn.transaction_type == "SELL":
                sell_qty = txn.quantity
                sell_price = txn.price
                for lot in lots:
                    if sell_qty <= 0:
                        break
                    if lot["remaining"] <= 0:
                        continue
                    matched = min(lot["remaining"], sell_qty)
                    # Calculate realized P&L for this match
                    sell_value = matched * sell_price
                    buy_cost = matched * lot["buy_price"]
                    total_realized_pl += (sell_value - buy_cost)
                    
                    lot["remaining"] -= matched
                    lot["cost_basis"] -= matched * lot["buy_price"]
                    sell_qty -= matched

        total_quantity = sum(l["remaining"] for l in lots)
        total_invested = sum(l["cost_basis"] for l in lots)
        
        # Get current price for P&L calculation
        current_price = get_current_price(portfolio.ticker)
        
        if current_price and total_quantity > 0:
            current_value = total_quantity * current_price
            unrealized_pl = current_value - total_invested
        elif total_quantity <= 0:
            current_value = 0
            unrealized_pl = 0.0
        else:
            current_value = 0
            unrealized_pl = -total_invested
        
        pl = unrealized_pl + total_realized_pl
        total_pl += pl
        
        summary.append({
            "id": portfolio.id,
            "ticker": portfolio.ticker,
            "description": portfolio.ticker_description or portfolio.ticker,
            "quantity": round(total_quantity, 4),
            "total_invested": round(total_invested, 2),
            "current_price": current_price,
            "current_value": round(current_value, 2) if current_value else 0,
            "profit_loss": round(pl, 2),
        })
    
    return {
        "year": year,
        "records": summary,
        "total_profit_loss": round(total_pl, 2)
    }


@router.get("/portfolio/{portfolio_id}")
def api_portfolio_details(
    request: Request,
    portfolio_id: int,
    year: int = Query(None),
    db: Session = Depends(get_db)
):
    """Get portfolio details: BUY lots with remaining qty, P&L, and sell history."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user.id)
        .first()
    )
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    if year is None:
        year = datetime.now().year

    # Get all transactions for this portfolio filtered by year
    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.portfolio_id == portfolio.id,
            Transaction.date >= datetime(year, 1, 1),
            Transaction.date < datetime(year + 1, 1, 1)
        )
        .order_by(Transaction.date)
        .all()
    )
    
    # Build lots: each BUY creates a lot, each SELL reduces lots FIFO-style
    current_price = get_current_price(portfolio.ticker)
    
    buy_lots = []
    # Track running sell queue (FIFO matching)
    sell_queue = []
    
    for txn in transactions:
        if txn.transaction_type == "BUY":
            lot = {
                "txn_id": txn.id,
                "date": txn.date.strftime("%Y-%m-%d"),
                "quantity": txn.quantity,
                "remaining": txn.quantity,
                "buy_price": txn.price,
                "cost_basis": txn.quantity * txn.price,
                "realized_pl": 0.0,
                "unrealized_pl": 0.0,
                "avg_sell_price": None,
                "total_sold": 0.0,
                "sells": [],
            }
            buy_lots.append(lot)
        elif txn.transaction_type == "SELL":
            sell_qty = txn.quantity
            sell_queue.append({"txn": txn, "remaining": sell_qty})
    
    # FIFO matching: sells reduce earliest remaining lots
    for sell_item in sell_queue:
        sell_qty = sell_item["remaining"]
        sell_price = sell_item["txn"].price
        total_sell_value = sell_qty * sell_price
        
        for lot in buy_lots:
            if sell_qty <= 0:
                break
            available = lot["remaining"]
            if available <= 0:
                continue
            
            matched = min(available, sell_qty)
            sell_value = matched * sell_price
            buy_cost = matched * lot["buy_price"]
            lot["realized_pl"] += sell_value - buy_cost
            lot["remaining"] -= matched
            lot["total_sold"] += matched
            
            lot["sells"].append({
                "txn_id": sell_item["txn"].id,
                "date": sell_item["txn"].date.strftime("%Y-%m-%d"),
                "quantity": matched,
                "price": sell_price,
            })
            
            sell_qty -= matched
    
    # Calculate unrealized P&L for lots with remaining quantity
    for lot in buy_lots:
        if lot["remaining"] > 0 and current_price:
            lot["unrealized_pl"] = lot["remaining"] * (current_price - lot["buy_price"])
        # Calculate weighted avg sell price
        if lot["total_sold"] > 0:
            total_sell_val = sum(s["quantity"] * s["price"] for s in lot["sells"])
            lot["avg_sell_price"] = total_sell_val / lot["total_sold"]
    
    # Reverse sells within each lot for display (newest first)
    for lot in buy_lots:
        lot["sells"].reverse()
    
    return {
        "portfolio": {
            "id": portfolio.id,
            "ticker": portfolio.ticker,
            "description": portfolio.ticker_description or portfolio.ticker,
        },
        "current_price": current_price,
        "selected_year": year,
        "lots": buy_lots,
    }


@router.post("/portfolio")
def api_create_portfolio(
    request: Request,
    ticker: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db)
):
    """Create a new portfolio for the user."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Check if portfolio already exists
    existing = (
        db.query(Portfolio)
        .filter(Portfolio.user_id == user.id, Portfolio.ticker == ticker)
        .first()
    )
    if existing:
        return {"id": existing.id, "ticker": existing.ticker}
    
    portfolio = Portfolio(
        user_id=user.id,
        ticker=ticker.upper(),
        ticker_description=description
    )
    db.add(portfolio)
    db.commit()
    db.refresh(portfolio)
    
    return {"id": portfolio.id, "ticker": portfolio.ticker}


@router.post("/portfolio/{portfolio_id}/transaction/buy")
def api_add_buy(
    request: Request,
    portfolio_id: int,
    quantity: float = Form(...),
    price: float = Form(...),
    date: str = Form(...),
    db: Session = Depends(get_db)
):
    """Add a BUY transaction to a portfolio."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user.id)
        .first()
    )
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    txn = Transaction(
        portfolio_id=portfolio.id,
        transaction_type="BUY",
        quantity=quantity,
        price=price,
        date=datetime.strptime(date, "%Y-%m-%d")
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)

    return {"id": txn.id}


@router.post("/portfolio/{portfolio_id}/transaction/sell")
def api_add_sell(
    request: Request,
    portfolio_id: int,
    buy_txn_id: int = Form(...),
    quantity: float = Form(...),
    price: float = Form(...),
    date: str = Form(...),
    db: Session = Depends(get_db)
):
    """Add a SELL transaction, validated against remaining lot quantity."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user.id)
        .first()
    )
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    # Verify the buy transaction exists and belongs to this portfolio
    buy_txn = (
        db.query(Transaction)
        .filter(
            Transaction.id == buy_txn_id,
            Transaction.portfolio_id == portfolio.id,
            Transaction.transaction_type == "BUY"
        )
        .first()
    )
    if not buy_txn:
        raise HTTPException(status_code=400, detail="Buy lot not found")

    # Calculate remaining quantity of this buy lot using FIFO
    all_txns = (
        db.query(Transaction)
        .filter(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.date)
        .all()
    )

    remaining = buy_txn.quantity
    sell_from_this = True
    for txn in all_txns:
        if txn.transaction_type == "BUY":
            if txn.id == buy_txn_id:
                sell_from_this = False  # don't count the lot itself
            # else skip, we only reduce remaining when processing sells
        elif txn.transaction_type == "SELL":
            if sell_from_this:
                # This sell already happened before, it's accounted for in remaining
                pass
            else:
                # Sells after this buy lot are not relevant yet
                pass

    # Simpler approach: recalculate remaining for this specific lot
    buy_date = buy_txn.date
    lot_remaining = buy_txn.quantity
    for txn in all_txns:
        if txn.id == buy_txn_id:
            continue
        if txn.transaction_type == "SELL" and txn.date >= buy_date:
            if lot_remaining <= 0:
                continue
            matched = min(lot_remaining, txn.quantity)
            lot_remaining -= matched

    if quantity > lot_remaining + 0.0001:  # small float tolerance
        raise HTTPException(
            status_code=400,
            detail=f"Cannot sell {quantity}. Only {lot_remaining:.4f} shares available in this lot."
        )

    txn = Transaction(
        portfolio_id=portfolio.id,
        transaction_type="SELL",
        quantity=quantity,
        price=price,
        date=datetime.strptime(date, "%Y-%m-%d")
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)

    return {"id": txn.id}


@router.post("/portfolio/{portfolio_id}/transaction")
def api_add_transaction(
    request: Request,
    portfolio_id: int,
    transaction_type: str = Form(...),
    quantity: float = Form(...),
    price: float = Form(...),
    date: str = Form(...),
    db: Session = Depends(get_db)
):
    """Add a transaction to a portfolio."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user.id)
        .first()
    )
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    txn = Transaction(
        portfolio_id=portfolio.id,
        transaction_type=transaction_type.upper(),
        quantity=quantity,
        price=price,
        date=datetime.strptime(date, "%Y-%m-%d")
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    
    return {"id": txn.id}


@router.put("/portfolio/{portfolio_id}/transaction/{transaction_id}")
def api_update_transaction(
    request: Request,
    portfolio_id: int,
    transaction_id: int,
    transaction_type: str = Form(None),
    quantity: float = Form(None),
    price: float = Form(None),
    date: str = Form(None),
    db: Session = Depends(get_db)
):
    """Update a transaction."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    txn = (
        db.query(Transaction)
        .join(Portfolio)
        .filter(
            Transaction.id == transaction_id,
            Portfolio.user_id == user.id
        )
        .first()
    )
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    if transaction_type:
        txn.transaction_type = transaction_type.upper()
    if quantity is not None:
        txn.quantity = quantity
    if price is not None:
        txn.price = price
    if date:
        txn.date = datetime.strptime(date, "%Y-%m-%d")
    
    db.commit()
    return {"id": txn.id}


@router.delete("/portfolio/{portfolio_id}/transaction/{transaction_id}")
def api_delete_transaction(
    request: Request,
    portfolio_id: int,
    transaction_id: int,
    db: Session = Depends(get_db)
):
    """Delete a transaction."""
    user = get_user_from_request(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    txn = (
        db.query(Transaction)
        .join(Portfolio)
        .filter(
            Transaction.id == transaction_id,
            Portfolio.user_id == user.id
        )
        .first()
    )
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    db.delete(txn)
    db.commit()
    return {"deleted": True}
