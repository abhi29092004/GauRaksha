import os
import math
import secrets
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from auth import get_current_user
from models import Cattle, FinanceRecord, User, VetConsultation

router = APIRouter(dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)

class SymptomInput(BaseModel):
    cattle_id: Optional[int] = Field(default=None, gt=0)
    farmer_name: str = Field(default="Farm user", min_length=1, max_length=100)
    symptoms: str = Field(min_length=5, max_length=2000)

class ClinicSearchInput(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: int = Field(default=25, ge=1, le=50)

class PrescriptionInput(BaseModel):
    consultation_id: int = Field(gt=0)
    vet_name: str = Field(min_length=1, max_length=100)
    prescription: str = Field(min_length=1, max_length=4000)
    med_cost: float = Field(default=0.0, ge=0)


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
OLLAMA_TIMEOUT = httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=5.0)
OVERPASS_ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://ovp.dresel.systems/api-as/interpreter",
)

SYSTEM_PROMPT = """You provide cautious animal-health information to a farmer. You are not a veterinarian and must not diagnose, prescribe medicines, or give medication doses.
Use plain, direct language. Do not claim certainty or invent facts not in the report.
Start with safe steps the farmer can take while arranging appropriate care.
Clearly state when a veterinarian should be contacted urgently. If symptoms may be severe, advise contacting a veterinarian now rather than waiting for more information.
Do not recommend force-feeding, unverified home remedies, or physical procedures.
Keep the response brief and use these headings: What to do now; When to call a vet; Important.
Under Important, say this is general information, not a diagnosis or treatment plan."""

OFFLINE_GUIDANCE = (
    "Sorry, I couldn't reach the local AI guidance service, so I can't give a tailored response right now. "
    "Keep the animal calm and away from hazards while arranging care. Contact a veterinarian urgently if it "
    "is struggling to breathe, has collapsed, is bleeding heavily, or is rapidly getting worse. "
    "Do not give medicine without a veterinarian's advice. If symptoms are stable, try again shortly."
)

async def get_ai_response(symptoms: str) -> tuple[str, str]:
    prompt = f"{SYSTEM_PROMPT}\n\nSymptoms reported: {symptoms}\n\nResponse:"
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.post(OLLAMA_URL, json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            })
            resp.raise_for_status()
            data = resp.json()
            response_text = data.get("response") if isinstance(data, dict) else None
            text = response_text.strip() if isinstance(response_text, str) else ""
            if text:
                return text, "local_model"
            logger.warning("Ollama returned an empty or malformed guidance response.")
    except httpx.TimeoutException:
        logger.warning("Ollama guidance request timed out; the local model may still be loading.")
    except httpx.HTTPStatusError as error:
        logger.warning("Ollama guidance service returned HTTP %s.", error.response.status_code)
    except httpx.HTTPError as error:
        logger.warning("Ollama guidance request failed: %s.", type(error).__name__)
    except ValueError:
        logger.warning("Ollama guidance service returned invalid JSON.")
    return OFFLINE_GUIDANCE, "offline"


async def _publish_consultation_update(
    request: Request,
    consultation: VetConsultation,
    farm_id: int,
):
    try:
        await request.app.state.sio.emit(
            "consultation_update",
            {"consultation_id": consultation.id, "status": consultation.status},
            room=f"farm:{farm_id}:vet_updates",
        )
    except Exception:
        logger.exception(
            "Consultation %s was saved, but its live update could not be published.",
            consultation.id,
        )


@router.post("/first-aid", summary="Level 1 — AI first-aid response")
async def first_aid(
    payload: SymptomInput,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.cattle_id is not None:
        animal = db.query(Cattle.id).filter(
            Cattle.id == payload.cattle_id,
            Cattle.farm_id == user.farm_id,
        ).first()
        if animal is None:
            raise HTTPException(404, "Animal not found")

    ai_text, guidance_source = await get_ai_response(payload.symptoms)

    consultation = VetConsultation(
        cattle_id   = payload.cattle_id,
        farmer_name = user.full_name,
        symptoms    = payload.symptoms,
        ai_response = ai_text,
        level       = "ai",
        farm_id     = user.farm_id,
    )
    db.add(consultation)
    db.commit()
    db.refresh(consultation)

    await _publish_consultation_update(request, consultation, user.farm_id)

    return {
        "consultation_id": consultation.id,
        "level":           "ai",
        "ai_response":     ai_text,
        "guidance_source": guidance_source,
        "message":         "Case saved. Contact a veterinarian for diagnosis or treatment.",
    }


def _distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius_km = 6371.0
    lat_delta = math.radians(lat2 - lat1)
    lng_delta = math.radians(lng2 - lng1)
    value = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(lng_delta / 2) ** 2
    )
    return earth_radius_km * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def _element_coordinates(element: dict) -> Optional[tuple[float, float]]:
    point = element if element.get("type") == "node" else element.get("center", {})
    try:
        return float(point["lat"]), float(point["lon"])
    except (KeyError, TypeError, ValueError):
        return None


@router.post("/map", summary="Search nearby veterinary listings from OpenStreetMap")
async def get_nearby_vets(search: ClinicSearchInput):
    lat = search.lat
    lng = search.lng
    radius_km = search.radius_km
    radius_m = radius_km * 1000
    query = f"""[out:json][timeout:15];
(
  nwr(around:{radius_m},{lat},{lng})["amenity"="veterinary"];
  nwr(around:{radius_m},{lat},{lng})["healthcare"="veterinary"];
  nwr(around:{radius_m},{lat},{lng})["office"="veterinarian"];
);
out center tags;"""

    payload = None
    last_error = None
    async with httpx.AsyncClient(
        timeout=18,
        headers={"User-Agent": "GauRaksha/1.0 (veterinary clinic lookup)"},
    ) as client:
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                response = await client.post(endpoint, data={"data": query})
                response.raise_for_status()
                payload = response.json()
                break
            except (httpx.HTTPError, ValueError) as error:
                last_error = error

    if payload is None:
        raise HTTPException(
            503,
            "Clinic listings are temporarily unavailable. Try again or use a map search.",
        ) from last_error

    clinics = []
    seen = set()
    for element in payload.get("elements", []):
        coordinates = _element_coordinates(element)
        if coordinates is None:
            continue
        clinic_lat, clinic_lng = coordinates
        tags = element.get("tags") or {}
        osm_type = element.get("type")
        osm_id = element.get("id")
        if not osm_type or not osm_id or (osm_type, osm_id) in seen:
            continue
        seen.add((osm_type, osm_id))
        address = " ".join(
            value for value in (
                " ".join(part for part in (tags.get("addr:housenumber"), tags.get("addr:street")) if part),
                tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village"),
                tags.get("addr:postcode"),
            ) if value
        )
        clinics.append({
            "osm_type": osm_type,
            "osm_id": osm_id,
            "name": tags.get("name") or tags.get("operator") or "Unnamed veterinary clinic",
            "lat": clinic_lat,
            "lng": clinic_lng,
            "distance_km": round(_distance_km(lat, lng, clinic_lat, clinic_lng), 1),
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "address": address,
            "opening_hours": tags.get("opening_hours"),
        })

    clinics.sort(key=lambda clinic: clinic["distance_km"])
    return {
        "vets": clinics,
        "source": "OpenStreetMap",
        "attribution": "© OpenStreetMap contributors",
        "radius_km": radius_km,
        "searched_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/prescription/{consultation_id}", summary="Vet saves prescription")
async def save_prescription(
    consultation_id: int,
    payload: PrescriptionInput,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.consultation_id != consultation_id:
        raise HTTPException(422, "Consultation ID in the request must match the URL")

    c = db.query(VetConsultation).filter(
        VetConsultation.id == consultation_id,
        VetConsultation.farm_id == user.farm_id,
    ).first()
    if not c:
        raise HTTPException(404, "Consultation not found")

    c.vet_name     = payload.vet_name
    c.prescription = payload.prescription
    c.med_cost     = payload.med_cost
    c.level        = "video"
    c.status       = "closed"
    if payload.med_cost > 0:
        finance_entry = FinanceRecord(
            cattle_id   = c.cattle_id,
            record_type = "medicine",
            description = f"Vet prescription — {payload.vet_name}",
            amount      = -abs(payload.med_cost),   # expense = negative
            farm_id     = user.farm_id,
        )
        db.add(finance_entry)
    db.commit()

    await _publish_consultation_update(request, c, user.farm_id)

    return {
        "consultation_id": consultation_id,
        "prescription":    payload.prescription,
        "med_cost":        payload.med_cost,
        "finance_logged":  payload.med_cost > 0,
        "message":         "Prescription saved and expense logged to finance tracker.",
    }


@router.get("/consultations", summary="Recent saved consultation cases")
def list_consultations(
    status: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(VetConsultation).filter(VetConsultation.farm_id == user.farm_id)
    if status:
        q = q.filter(VetConsultation.status == status)
    return q.order_by(VetConsultation.created_at.desc()).limit(limit).all()


@router.get("/consultations/{consultation_id}", summary="Single consultation detail")
def get_consultation(
    consultation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(VetConsultation).filter(
        VetConsultation.id == consultation_id,
        VetConsultation.farm_id == user.farm_id,
    ).first()
    if not c:
        raise HTTPException(404, "Consultation not found")
    return c


@router.post("/video-room", summary="Create a shareable Jitsi video room")
def create_video_room():
    jitsi_domain = "meet.jit.si"
    room = f"gau-raksha-{secrets.token_urlsafe(24)}"
    return {
        "room": room,
        "url": f"https://{jitsi_domain}/{room}",
        "provider": "Jitsi Meet",
        "note": (
            "This public room is protected only by its unpredictable link. "
            "Share it directly with a veterinarian; this app does not contact or invite a clinic."
        ),
    }