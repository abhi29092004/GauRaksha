from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta

from database import get_db
from auth import get_current_user
from models import FinanceRecord, Buyer, Cattle, MilkTest, User

router = APIRouter(dependencies=[Depends(get_current_user)])


def _validate_farm_records(
    db: Session,
    farm_id: int,
    cattle_id: Optional[int] = None,
    milk_test_id: Optional[int] = None,
) -> None:
    if cattle_id is not None and db.query(Cattle.id).filter(
        Cattle.id == cattle_id,
        Cattle.farm_id == farm_id,
    ).first() is None:
        raise HTTPException(404, "Animal not found")
    if milk_test_id is not None and db.query(MilkTest.id).filter(
        MilkTest.id == milk_test_id,
        MilkTest.farm_id == farm_id,
    ).first() is None:
        raise HTTPException(404, "Milk test not found")


# ── Pydantic schemas ──────────────────────────────────────────────────────────
class MilkSaleInput(BaseModel):
    cattle_id:       Optional[int] = Field(default=None, gt=0)
    litres:          float = Field(gt=0, le=100000)
    price_per_litre: float = Field(gt=0, le=1000000)
    buyer_name:      Optional[str] = Field(default=None, max_length=200)
    milk_test_id:    Optional[int] = Field(default=None, gt=0)

class ExpenseInput(BaseModel):
    cattle_id:   Optional[int] = Field(default=None, gt=0)
    record_type: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=500)
    amount:      float = Field(gt=0, le=100000000)

class BuyerCreate(BaseModel):
    name:       str = Field(min_length=1, max_length=200)
    phone:      Optional[str] = Field(default=None, max_length=40)
    location:   Optional[str] = Field(default=None, max_length=200)
    buyer_type: Optional[str] = Field(default="individual", max_length=50)
    avg_price:  Optional[float] = Field(default=None, ge=0, le=1000000)


# ── Milk sale ─────────────────────────────────────────────────────────────────
@router.post("/milk-sale", summary="Record a milk sale — auto-attaches purity cert if available")
def record_milk_sale(
    payload: MilkSaleInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _validate_farm_records(db, user.farm_id, payload.cattle_id, payload.milk_test_id)
    total = round(payload.litres * payload.price_per_litre, 2)

    # Auto-attach latest passed milk test if not specified
    test_id = payload.milk_test_id
    if not test_id and payload.cattle_id:
        latest_test = (
            db.query(MilkTest)
            .filter(
                MilkTest.cattle_id == payload.cattle_id,
                MilkTest.verdict == "pass",
                MilkTest.farm_id == user.farm_id,
            )
            .order_by(MilkTest.tested_at.desc())
            .first()
        )
        if latest_test:
            test_id = latest_test.id

    record = FinanceRecord(
        cattle_id       = payload.cattle_id,
        record_type     = "milk_sale",
        description     = f"Milk sale — {payload.litres}L @ ₹{payload.price_per_litre}/L",
        amount          = total,
        litres          = payload.litres,
        price_per_litre = payload.price_per_litre,
        buyer_name      = payload.buyer_name,
        milk_test_id    = test_id,
        farm_id         = user.farm_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "record_id":       record.id,
        "total_amount":    total,
        "litres":          payload.litres,
        "price_per_litre": payload.price_per_litre,
        "certificate_attached": test_id is not None,
        "message":         f"Sale of ₹{total} recorded.",
    }


@router.post("/expense", summary="Record an expense (feed, medicine, etc.)")
def record_expense(
    payload: ExpenseInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _validate_farm_records(db, user.farm_id, payload.cattle_id)
    record = FinanceRecord(
        cattle_id   = payload.cattle_id,
        record_type = payload.record_type,
        description = payload.description,
        amount      = -abs(payload.amount),   # always negative
        farm_id     = user.farm_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"record_id": record.id, "amount": record.amount, "message": "Expense recorded."}


# ── Ledger ────────────────────────────────────────────────────────────────────
@router.get("/ledger", summary="Full transaction ledger")
def get_ledger(
    record_type: Optional[str] = None,
    cattle_id:   Optional[int] = None,
    limit:       int = Query(default=50, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if cattle_id is not None:
        _validate_farm_records(db, user.farm_id, cattle_id)
    q = db.query(FinanceRecord).filter(FinanceRecord.farm_id == user.farm_id)
    if record_type:
        q = q.filter(FinanceRecord.record_type == record_type)
    if cattle_id:
        q = q.filter(FinanceRecord.cattle_id == cattle_id)
    records = q.order_by(FinanceRecord.created_at.desc()).limit(limit).all()
    return records


# ── P&L report ────────────────────────────────────────────────────────────────
@router.get("/pl-report", summary="Monthly profit-and-loss report")
def pl_report(
    year: int = Query(default=None, ge=2000, le=2100),
    month: int = Query(default=None, ge=1, le=12),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now()
    year = year or now.year
    month = month or now.month
    records = (
        db.query(FinanceRecord)
        .filter(
            FinanceRecord.farm_id == user.farm_id,
            extract("year",  FinanceRecord.created_at) == year,
            extract("month", FinanceRecord.created_at) == month,
        )
        .all()
    )

    income   = sum(r.amount for r in records if r.amount > 0)
    expenses = sum(r.amount for r in records if r.amount < 0)
    net      = income + expenses

    breakdown = {}
    milk_litres = 0.0
    for r in records:
        t = r.record_type
        breakdown[t] = breakdown.get(t, 0) + r.amount
        if t == "milk_sale" and r.litres is not None:
            milk_litres += r.litres

    return {
        "period":    f"{year}-{month:02d}",
        "year":      year,
        "month":     month,
        "income":    round(income, 2),
        "expenses":  round(abs(expenses), 2),
        "net":       round(net, 2),
        "net_profit": round(net, 2),
        "milk_litres": round(milk_litres, 1),
        "profitable": net > 0,
        "breakdown": {k: round(v, 2) for k, v in breakdown.items()},
        "transaction_count": len(records),
    }


# ── Per-animal profitability ranking ─────────────────────────────────────────
@router.get("/animal-ranking", summary="Per-animal profitability ranking")
def animal_ranking(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cattle_list = db.query(Cattle).filter(Cattle.farm_id == user.farm_id).all()
    ranking = []

    for cow in cattle_list:
        records = db.query(FinanceRecord).filter(
            FinanceRecord.cattle_id == cow.id,
            FinanceRecord.farm_id == user.farm_id,
        ).all()
        income  = sum(r.amount for r in records if r.amount > 0)
        expense = sum(r.amount for r in records if r.amount < 0)
        net     = income + expense

        milk_litres = sum(r.litres for r in records if r.litres is not None)

        ranking.append({
            "cattle_id":   cow.id,
            "tag_number":  cow.tag_number,
            "name":        cow.name,
            "breed":       cow.breed,
            "income":      round(income, 2),
            "expenses":    round(abs(expense), 2),
            "net_profit":  round(net, 2),
            "total_litres": round(milk_litres, 1),
        })

    ranking.sort(key=lambda x: x["net_profit"], reverse=True)
    for i, item in enumerate(ranking):
        item["rank"] = i + 1

    return {"animals": ranking, "total_cattle": len(ranking)}


# ── Buyers directory ──────────────────────────────────────────────────────────
@router.post("/buyers", summary="Add a buyer to directory")
def add_buyer(
    payload: BuyerCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    buyer = Buyer(**payload.model_dump(), farm_id=user.farm_id)
    db.add(buyer)
    db.commit()
    db.refresh(buyer)
    return buyer

@router.get("/buyers", summary="List all buyers")
def list_buyers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Buyer).filter(Buyer.farm_id == user.farm_id).all()


# ── Dashboard summary ─────────────────────────────────────────────────────────
@router.get("/dashboard", summary="Finance dashboard summary")
def finance_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = datetime.now()
    today_start = datetime.combine(today.date(), datetime.min.time())
    tomorrow_start = today_start + timedelta(days=1)
    today_records = (
        db.query(FinanceRecord)
        .filter(
            FinanceRecord.farm_id == user.farm_id,
            FinanceRecord.created_at >= today_start,
            FinanceRecord.created_at < tomorrow_start,
        )
        .all()
    )
    month_records = (
        db.query(FinanceRecord)
        .filter(
            FinanceRecord.farm_id == user.farm_id,
            extract("year", FinanceRecord.created_at) == today.year,
            extract("month", FinanceRecord.created_at) == today.month,
        )
        .all()
    )
    week_start = today.date() - timedelta(days=6)
    daily_rows = (
        db.query(
            func.date(FinanceRecord.created_at).label("sale_date"),
            func.sum(FinanceRecord.litres).label("litres"),
            func.count(FinanceRecord.id).label("transactions"),
        )
        .filter(
            FinanceRecord.farm_id == user.farm_id,
            FinanceRecord.record_type == "milk_sale",
            FinanceRecord.created_at >= datetime.combine(week_start, datetime.min.time()),
            FinanceRecord.litres.isnot(None),
        )
        .group_by(func.date(FinanceRecord.created_at))
        .all()
    )
    daily_sales = {str(row.sale_date): row for row in daily_rows}
    daily_milk_sales = [
        {
            "date": (week_start + timedelta(days=offset)).isoformat(),
            "litres": round(float(daily_sales.get((week_start + timedelta(days=offset)).isoformat()).litres or 0), 1)
            if daily_sales.get((week_start + timedelta(days=offset)).isoformat()) else 0,
            "transactions": int(daily_sales.get((week_start + timedelta(days=offset)).isoformat()).transactions)
            if daily_sales.get((week_start + timedelta(days=offset)).isoformat()) else 0,
        }
        for offset in range(7)
    ]

    return {
        "today": {
            "income":   round(sum(r.amount for r in today_records if r.amount > 0), 2),
            "expenses": round(sum(abs(r.amount) for r in today_records if r.amount < 0), 2),
        },
        "this_month": {
            "income":   round(sum(r.amount for r in month_records if r.amount > 0), 2),
            "expenses": round(sum(abs(r.amount) for r in month_records if r.amount < 0), 2),
            "net":      round(sum(r.amount for r in month_records), 2),
        },
        "total_milk_litres": round(
            float(db.query(func.sum(FinanceRecord.litres)).filter(
                FinanceRecord.farm_id == user.farm_id,
                FinanceRecord.record_type == "milk_sale",
                FinanceRecord.litres.isnot(None),
            ).scalar() or 0), 1,
        ),
        "daily_milk_sales": daily_milk_sales,
        "total_buyers": db.query(Buyer).filter(Buyer.farm_id == user.farm_id).count(),
    }