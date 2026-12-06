from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
import joblib
import os
from sqlalchemy.exc import IntegrityError

from database import get_db
from auth import get_current_user
from models import Cattle, HealthRecord, User
import pandas as pd

router = APIRouter(dependencies=[Depends(get_current_user)])

_MOBILITY_MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "mobility_model.pkl")
_mobility_bundle = joblib.load(_MOBILITY_MODEL_PATH) if os.path.exists(_MOBILITY_MODEL_PATH) else None

FEATURES = ["temperature","heart_rate","respiratory_rate","milk_yield","body_condition","activity_level"]

class CattleCreate(BaseModel):
    tag_number: str
    name:       Optional[str]   = None
    breed:      Optional[str]   = "Mixed"
    age_years:  Optional[float] = None
    weight_kg:  Optional[float] = None
    farm_node:  Optional[str]   = "node_1"

class HealthInput(BaseModel):
    cattle_id:        int = Field(gt=0)
    temperature:      float = Field(ge=34, le=43)
    heart_rate:       float = Field(ge=10, le=200)
    respiratory_rate: float = Field(ge=1, le=120)
    milk_yield:       float = Field(ge=0, le=100)
    body_condition:   float = Field(ge=1, le=5)
    activity_level:   float = Field(ge=0, le=10)
    farm_node:        Optional[str] = "node_1"

class MobilityInput(BaseModel):
    lactation_number: int = Field(ge=1, le=9)
    milk_yield_kg: float = Field(ge=0, le=100)
    body_condition_score: float = Field(ge=1, le=5)
    mean_heart_rate_bpm: float = Field(gt=0, le=200)
    rmssd_ms: float = Field(ge=0, le=1000)
    pnn50_percent: float = Field(ge=0, le=100)
    lf_hf_ratio: float = Field(ge=0, le=1000)

    def as_model_row(self, features):
        values = self.dict()
        return pd.DataFrame([{name: values[name] for name in features}], columns=features)


@router.get("/mobility-model-info", summary="Validation details for the mobility screening model")
def mobility_model_info():
    if _mobility_bundle is None:
        return {"status": "not_trained", "message": "Run ml/prepare_public_datasets.py and ml/train_mobility_model.py."}
    metrics = _mobility_bundle["metrics"]
    return {
        "status": "ready" if metrics["deployable"] else "validation_failed",
        "metrics": metrics,
        "features": _mobility_bundle["features"],
    }


@router.post("/mobility-predict", summary="Estimate a mobility score from measured physiology")
def mobility_predict(payload: MobilityInput):
    if _mobility_bundle is None:
        raise HTTPException(503, "Mobility model is not trained. Run the documented training steps first.")
    metrics = _mobility_bundle["metrics"]
    if not metrics["deployable"]:
        raise HTTPException(
            503,
            "The trained model did not beat the validation baseline and is not enabled for screening.",
        )
    row = payload.as_model_row(_mobility_bundle["features"])
    prediction = float(_mobility_bundle["pipeline"].predict(row)[0])
    estimate = min(4.0, max(1.0, prediction))
    margin = float(_mobility_bundle["interval_abs_error_score"])
    return {
        "mobility_score": round(estimate, 1),
        "lower_estimate": round(max(1.0, estimate - margin), 1),
        "upper_estimate": round(min(4.0, estimate + margin), 1),
        "model": metrics["model"],
        "validation": metrics["validation"],
        "note": (
            "Research screening estimate trained on a single regional dairy dataset. "
            "It is not a diagnosis; check the animal's movement and ask a veterinarian "
            "to assess concerning changes."
        ),
    }


def predict_health_risk(data: HealthInput):
    # Fixed thresholds provide a screening signal, not a diagnosis.
    score = 0.0
    if data.temperature < 37.5 or data.temperature > 40.0: score += 0.30
    elif data.temperature > 39.5: score += 0.15
    if data.heart_rate < 40 or data.heart_rate > 80: score += 0.20
    if data.respiratory_rate > 40: score += 0.20
    if data.milk_yield < 5: score += 0.15
    if data.body_condition < 2.0: score += 0.10
    if data.activity_level < 2: score += 0.05
    score = min(score, 1.0)
    label = "low" if score < 0.3 else ("medium" if score < 0.6 else "high")
    return round(score, 3), label, None, None, "rules"


@router.post("/cattle", summary="Register a new animal")
def create_cattle(
    payload: CattleCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(Cattle).filter(
        Cattle.tag_number == payload.tag_number,
        Cattle.farm_id == user.farm_id,
    ).first()
    if existing:
        raise HTTPException(400, f"Tag {payload.tag_number} already registered")
    cow = Cattle(**payload.model_dump(), farm_id=user.farm_id)
    db.add(cow)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, f"Tag {payload.tag_number} already registered") from error
    db.refresh(cow)
    return {"id": cow.id, "tag_number": cow.tag_number, "message": "Cattle registered"}

@router.get("/cattle", summary="List all cattle")
def list_cattle(
    farm_node: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Cattle).filter(Cattle.farm_id == user.farm_id)
    if farm_node: q = q.filter(Cattle.farm_node == farm_node)
    return q.all()

@router.get("/cattle/{cattle_id}", summary="Get single animal")
def get_cattle(
    cattle_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cow = db.query(Cattle).filter(
        Cattle.id == cattle_id,
        Cattle.farm_id == user.farm_id,
    ).first()
    if not cow: raise HTTPException(404, "Cattle not found")
    return cow

@router.post("/predict", summary="Run health risk prediction for one animal")
def predict(
    payload: HealthInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cow = db.query(Cattle).filter(
        Cattle.id == payload.cattle_id,
        Cattle.farm_id == user.farm_id,
    ).first()
    if not cow: raise HTTPException(404, "Cattle not found")

    risk_score, risk_label, confidence, probabilities, model_used = predict_health_risk(payload)

    record = HealthRecord(
        cattle_id=payload.cattle_id, temperature=payload.temperature,
        heart_rate=payload.heart_rate, respiratory_rate=payload.respiratory_rate,
        milk_yield=payload.milk_yield, body_condition=payload.body_condition,
        activity_level=payload.activity_level, risk_score=risk_score,
        risk_label=risk_label, farm_node=payload.farm_node,
        farm_id=user.farm_id,
    )
    db.add(record); db.commit(); db.refresh(record)

    response = {
        "cattle_id": payload.cattle_id, "tag_number": cow.tag_number,
        "risk_score": round(risk_score, 3), "risk_label": risk_label,
        "record_id": record.id, "alert": risk_label == "high",
        "model_used": model_used,
        "advice": {
            "low": "Animal appears healthy. Continue routine monitoring.",
            "medium": "Monitor closely. Check feed and water intake.",
            "high": "Immediate vet attention recommended. Isolate animal.",
        }[risk_label],
    }
    if probabilities is not None:
        response["probabilities"] = {
            "low": round(probabilities[0], 3),
            "medium": round(probabilities[1], 3),
            "high": round(probabilities[2], 3),
        }
        response["confidence"] = round(confidence, 3)
    return response

@router.get("/model-info", summary="Method used for general vital-sign screening")
def model_info():
    return {
        "status": "rule_based",
        "message": "General vital-sign screening uses fixed rules; the mobility screening model is available separately.",
    }

@router.get("/recent-records", summary="Recent health screening records for this farm")
def get_recent_records(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(HealthRecord, Cattle.tag_number, Cattle.name)
        .join(Cattle, HealthRecord.cattle_id == Cattle.id)
        .filter(
            HealthRecord.farm_id == user.farm_id,
            Cattle.farm_id == user.farm_id,
        )
        .order_by(HealthRecord.recorded_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": record.id,
            "cattle_id": record.cattle_id,
            "tag_number": tag_number,
            "animal_name": animal_name,
            "temperature": record.temperature,
            "heart_rate": record.heart_rate,
            "respiratory_rate": record.respiratory_rate,
            "milk_yield": record.milk_yield,
            "body_condition": record.body_condition,
            "activity_level": record.activity_level,
            "risk_score": record.risk_score,
            "risk_label": record.risk_label,
            "recorded_at": record.recorded_at,
        }
        for record, tag_number, animal_name in rows
    ]

@router.get("/records/{cattle_id}", summary="Get health history for an animal")
def get_records(
    cattle_id: int,
    limit: int = 20,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cow = db.query(Cattle.id).filter(
        Cattle.id == cattle_id,
        Cattle.farm_id == user.farm_id,
    ).first()
    if cow is None:
        raise HTTPException(404, "Cattle not found")
    return (db.query(HealthRecord).filter(
                HealthRecord.cattle_id == cattle_id,
                HealthRecord.farm_id == user.farm_id,
            )
            .order_by(HealthRecord.recorded_at.desc()).limit(limit).all())

@router.get("/alerts", summary="All high-risk animals right now")
def get_alerts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from sqlalchemy import func
    subq = (db.query(HealthRecord.cattle_id, func.max(HealthRecord.recorded_at).label("latest"))
            .filter(HealthRecord.farm_id == user.farm_id)
            .group_by(HealthRecord.cattle_id).subquery())
    high_risk = (db.query(HealthRecord)
                 .join(subq, (HealthRecord.cattle_id == subq.c.cattle_id) &
                             (HealthRecord.recorded_at == subq.c.latest))
                 .filter(
                     HealthRecord.risk_label == "high",
                     HealthRecord.farm_id == user.farm_id,
                 ).all())
    return {"total_alerts": len(high_risk), "animals": high_risk}

@router.get("/dashboard-stats", summary="Summary stats for the dashboard")
def dashboard_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from sqlalchemy import func
    total_cattle = db.query(Cattle).filter(Cattle.farm_id == user.farm_id).count()
    total_records = db.query(HealthRecord).filter(HealthRecord.farm_id == user.farm_id).count()
    subq = (db.query(HealthRecord.cattle_id, func.max(HealthRecord.recorded_at).label("latest"))
            .filter(HealthRecord.farm_id == user.farm_id)
            .group_by(HealthRecord.cattle_id).subquery())
    latest = (db.query(HealthRecord)
              .join(subq, (HealthRecord.cattle_id == subq.c.cattle_id) &
                          (HealthRecord.recorded_at == subq.c.latest))
              .filter(HealthRecord.farm_id == user.farm_id).all())
    return {
        "total_cattle": total_cattle,
        "high_risk":    sum(1 for r in latest if r.risk_label == "high"),
        "medium_risk":  sum(1 for r in latest if r.risk_label == "medium"),
        "low_risk":     sum(1 for r in latest if r.risk_label == "low"),
        "total_records": total_records,
        "model": "rule_based",
    }
