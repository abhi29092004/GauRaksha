from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import (
    Buyer,
    Cattle,
    DemoSampleExpansion,
    DemoSampleSeed,
    FinanceRecord,
    HealthRecord,
    MilkTest,
    User,
)
from routers.health import HealthInput, predict_health_risk
from routers.milk import MilkTestInput, classify_milk

router = APIRouter(dependencies=[Depends(get_current_user)])

SAMPLE_CATTLE = (
    ("Mixed dairy", 4.0, 410.0),
    ("Jersey cross", 3.0, 365.0),
    ("Sahiwal", 5.0, 395.0),
    ("Gir cross", 2.5, 340.0),
    ("Holstein cross", 3.5, 385.0),
    ("Red Sindhi", 4.5, 330.0),
    ("Kankrej", 3.5, 420.0),
    ("Tharparkar", 4.0, 360.0),
    ("Brown Swiss cross", 2.5, 375.0),
    ("Ongole cross", 5.0, 460.0),
)
LEGACY_SAMPLE_CATTLE_COUNT = 4
SAMPLE_BUYERS = (
    ("Sample Buyer A", "dairy", 38.0),
    ("Sample Buyer B", "cooperative", 36.5),
    ("Sample Buyer C", "individual", 34.0),
)
SAMPLE_COUNTS = {
    "cattle": len(SAMPLE_CATTLE),
    "health_records": len(SAMPLE_CATTLE) * 4,
    "milk_tests": len(SAMPLE_CATTLE) * 3,
    "milk_sales": 14 + (5 * len(SAMPLE_CATTLE)),
    "expenses": 6 * len(SAMPLE_CATTLE),
    "buyers": len(SAMPLE_BUYERS),
}


def _at_hour(day: date, hour: int) -> datetime:
    return datetime.combine(day, datetime.min.time()).replace(hour=hour)


def _previous_month_dates(today: date, count: int):
    month_cursor = today.replace(day=1)
    for _ in range(count):
        previous_month_end = month_cursor - timedelta(days=1)
        month_cursor = previous_month_end.replace(day=1)
        yield month_cursor.replace(day=15)


@router.get("/status", summary="Check whether this farm has sample data")
def sample_data_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seed_exists = db.query(DemoSampleSeed.id).filter(
        DemoSampleSeed.farm_id == user.farm_id,
    ).first() is not None
    expansion_exists = db.query(DemoSampleExpansion.id).filter(
        DemoSampleExpansion.farm_id == user.farm_id,
    ).first() is not None
    return {"loaded": seed_exists and expansion_exists}


@router.post("/sample-data", summary="Add a labeled sample dataset to this farm")
def load_sample_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seed = db.query(DemoSampleSeed.id).filter(
        DemoSampleSeed.farm_id == user.farm_id,
    ).first()
    expansion = db.query(DemoSampleExpansion.id).filter(
        DemoSampleExpansion.farm_id == user.farm_id,
    ).first()
    if seed and expansion:
        return {"loaded": True, "already_loaded": True, "counts": SAMPLE_COUNTS}

    initial_load = seed is None
    sample_cow_indices = (
        list(range(len(SAMPLE_CATTLE)))
        if initial_load
        else list(range(LEGACY_SAMPLE_CATTLE_COUNT, len(SAMPLE_CATTLE)))
    )
    sample_tags = [f"SAMPLE-{index + 1:03d}" for index in sample_cow_indices]
    conflicting_tag = db.query(Cattle.tag_number).filter(
        Cattle.farm_id == user.farm_id,
        Cattle.tag_number.in_(sample_tags),
    ).first()
    if conflicting_tag:
        raise HTTPException(
            409,
            "A reserved sample animal tag is already in use. No sample data was added.",
        )

    today = date.today()
    cattle_by_index = {
        cow_index: Cattle(
            tag_number=f"SAMPLE-{cow_index + 1:03d}",
            name=f"Sample cow {cow_index + 1}",
            breed=SAMPLE_CATTLE[cow_index][0],
            age_years=SAMPLE_CATTLE[cow_index][1],
            weight_kg=SAMPLE_CATTLE[cow_index][2],
            farm_node="sample-herd",
            farm_id=user.farm_id,
        )
        for cow_index in sample_cow_indices
    }
    buyers = [
        Buyer(
            name=name,
            location="Sample location",
            buyer_type=buyer_type,
            avg_price=price,
            farm_id=user.farm_id,
        )
        for name, buyer_type, price in SAMPLE_BUYERS
    ] if initial_load else []

    if initial_load:
        db.add(DemoSampleSeed(farm_id=user.farm_id))
    db.add(DemoSampleExpansion(farm_id=user.farm_id))
    db.add_all(list(cattle_by_index.values()) + buyers)

    try:
        db.flush()

        for cow_index in sample_cow_indices:
            cow = cattle_by_index[cow_index]
            for days_ago in (90, 30, 7, 0):
                readings = {
                    "cattle_id": cow.id,
                    "temperature": 38.6,
                    "heart_rate": 58 + cow_index,
                    "respiratory_rate": 23 + cow_index,
                    "milk_yield": 11.0 + cow_index,
                    "body_condition": 3.0 + (cow_index * 0.1),
                    "activity_level": 6.0 + (cow_index * 0.2),
                    "farm_node": "sample-herd",
                }
                if cow_index == 0 and days_ago == 0:
                    readings["temperature"] = 40.2

                payload = HealthInput(**readings)
                risk_score, risk_label, _, _, _ = predict_health_risk(payload)
                db.add(HealthRecord(
                    cattle_id=cow.id,
                    temperature=payload.temperature,
                    heart_rate=payload.heart_rate,
                    respiratory_rate=payload.respiratory_rate,
                    milk_yield=payload.milk_yield,
                    body_condition=payload.body_condition,
                    activity_level=payload.activity_level,
                    risk_score=risk_score,
                    risk_label=risk_label,
                    farm_node=payload.farm_node,
                    farm_id=user.farm_id,
                    recorded_at=_at_hour(today - timedelta(days=days_ago), 9),
                ))

        latest_pass_test_ids = {}
        for cow_index in sample_cow_indices:
            cow = cattle_by_index[cow_index]
            for days_ago in (90, 30, 0):
                readings = {
                    "cattle_id": cow.id,
                    "fat_percent": 4.2 + (cow_index * 0.1),
                    "snf_percent": 8.4,
                    "ph_level": 6.7,
                    "temperature": 8.0,
                    "adulteration": 0.05,
                    "bacteria_count": 50.0,
                }
                if cow_index == 3 and days_ago == 30:
                    readings["temperature"] = 12.0

                payload = MilkTestInput(**readings)
                verdict, purity_score, _ = classify_milk(payload)
                test = MilkTest(
                    cattle_id=cow.id,
                    fat_percent=payload.fat_percent,
                    snf_percent=payload.snf_percent,
                    ph_level=payload.ph_level,
                    temperature=payload.temperature,
                    adulteration=payload.adulteration,
                    bacteria_count=payload.bacteria_count,
                    verdict=verdict,
                    purity_score=purity_score,
                    farm_id=user.farm_id,
                    tested_at=_at_hour(today - timedelta(days=days_ago), 8),
                )
                db.add(test)
                db.flush()
                if verdict == "pass":
                    latest_pass_test_ids[cow.id] = test.id

        def add_sample_sale(sale_date: date, cow_index: int):
            cow = cattle_by_index[cow_index]
            litres = float(8 + ((sale_date.day + cow_index) % 7))
            price = float(34 + ((sale_date.day + cow_index) % 6))
            buyer_name = SAMPLE_BUYERS[(sale_date.day + cow_index) % len(SAMPLE_BUYERS)][0]
            db.add(FinanceRecord(
                cattle_id=cow.id,
                record_type="milk_sale",
                description=f"SAMPLE DATA — {litres:g} L @ ₹{price:g}/L",
                amount=round(litres * price, 2),
                litres=litres,
                price_per_litre=price,
                buyer_name=buyer_name,
                milk_test_id=latest_pass_test_ids.get(cow.id),
                farm_id=user.farm_id,
                created_at=_at_hour(sale_date, 10),
            ))

        if initial_load:
            for days_ago in range(13, -1, -1):
                add_sample_sale(today - timedelta(days=days_ago), days_ago % len(SAMPLE_CATTLE))

        for sale_date in _previous_month_dates(today, 5):
            for cow_index in sample_cow_indices:
                add_sample_sale(sale_date, cow_index)

        expense_dates = [today, *_previous_month_dates(today, 5)]
        for month_index, expense_date in enumerate(expense_dates):
            for cow_index in sample_cow_indices:
                cow = cattle_by_index[cow_index]
                amount = 850.0 + (cow_index * 75.0) + (month_index * 25.0)
                db.add(FinanceRecord(
                    cattle_id=cow.id,
                    record_type="feed",
                    description=f"SAMPLE DATA — Feed cost, month {month_index + 1}",
                    amount=-amount,
                    farm_id=user.farm_id,
                    created_at=_at_hour(expense_date, 15),
                ))

        db.commit()
    except IntegrityError as error:
        db.rollback()
        if db.query(DemoSampleExpansion.id).filter(
            DemoSampleExpansion.farm_id == user.farm_id,
        ).first():
            return {"loaded": True, "already_loaded": True, "counts": SAMPLE_COUNTS}
        if initial_load and db.query(DemoSampleSeed.id).filter(
            DemoSampleSeed.farm_id == user.farm_id,
        ).first():
            return {"loaded": True, "already_loaded": True, "counts": SAMPLE_COUNTS}
        raise HTTPException(
            409,
            "Sample data could not be added because a sample animal tag is already in use.",
        ) from error

    return {
        "loaded": True,
        "already_loaded": False,
        "counts": SAMPLE_COUNTS,
        "message": "Synthetic sample records were added without changing existing farm data.",
    }
