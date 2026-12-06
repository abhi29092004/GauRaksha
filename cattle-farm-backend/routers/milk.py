from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import os

from database import get_db
from auth import get_current_user
from models import Cattle, MilkTest, FinanceRecord, User

router = APIRouter(dependencies=[Depends(get_current_user)])

CERT_DIR = "certificates"
os.makedirs(CERT_DIR, exist_ok=True)


# ── Pydantic schemas ──────────────────────────────────────────────────────────
class MilkTestInput(BaseModel):
    cattle_id:      Optional[int] = Field(default=None, gt=0)
    fat_percent:    float = Field(ge=0, le=20)
    snf_percent:    float = Field(ge=0, le=20)
    ph_level:        float = Field(ge=0, le=14)
    temperature:    float = Field(ge=-20, le=100)
    adulteration:   float = Field(ge=0, le=1)
    bacteria_count: float = Field(ge=0)


# ── Measurement-based quality screening ──────────────────────────────────────
def classify_milk(data: MilkTestInput):
    reasons = []
    checks = [
        (3.5 <= data.fat_percent <= 6.0, "Fat reading is outside the configured 3.5–6.0% range."),
        (8.0 <= data.snf_percent <= 9.0, "SNF reading is outside the configured 8.0–9.0% range."),
        (6.6 <= data.ph_level <= 6.8, "pH reading is outside the configured 6.6–6.8 range."),
        (data.temperature <= 10, "Sample temperature is above the configured 10°C threshold."),
        (data.adulteration < 0.15, "Adulteration sensor reading is above the configured 0.15 threshold."),
        (data.bacteria_count < 100, "Bacteria reading is at or above the configured 100 × 10³ CFU/ml threshold."),
    ]
    reasons.extend(message for passed, message in checks if not passed)
    verdict = "pass" if not reasons else "fail"
    passed_checks = len(checks) - len(reasons)
    score = round(passed_checks / len(checks) * 100, 1)
    return verdict, score, reasons

# ── PDF certificate generator ─────────────────────────────────────────────────
def generate_certificate(test: MilkTest, reasons: list) -> str:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        filename = f"{CERT_DIR}/milk_cert_{test.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        # Header
        title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=18, spaceAfter=6)
        story.append(Paragraph("Milk Quality Screening Report", title_style))
        story.append(Paragraph("Instrument readings compared with configured screening ranges.", styles["Normal"]))
        story.append(Spacer(1, 0.5 * cm))

        # Verdict banner
        verdict_color = colors.green if test.verdict == "pass" else colors.red
        verdict_style = ParagraphStyle(
            "verdict", parent=styles["Heading1"],
            textColor=verdict_color, fontSize=22
        )
        story.append(Paragraph(
            f"SCREENING: {'WITHIN RANGES' if test.verdict == 'pass' else 'CHECK REQUIRED'} — Readings in range: {test.purity_score}%",
            verdict_style
        ))
        story.append(Spacer(1, 0.5 * cm))

        # Test parameters table
        data = [
            ["Parameter", "Measured Value", "Standard Range", "Status"],
            ["Fat %",          f"{test.fat_percent}%",      "3.5 – 6.0 %",    "✓" if 3.5 <= test.fat_percent <= 6.0 else "✗"],
            ["SNF %",          f"{test.snf_percent}%",      "8.0 – 9.0 %",    "✓" if 8.0 <= test.snf_percent <= 9.0 else "✗"],
            ["pH Level",       f"{test.ph_level}",          "6.6 – 6.8",      "✓" if 6.6 <= test.ph_level <= 6.8 else "✗"],
            ["Temperature",    f"{test.temperature}°C",     "≤ 10°C",         "✓" if test.temperature <= 10 else "✗"],
            ["Adulteration",   f"{test.adulteration:.2f}",  "< 0.15",         "✓" if test.adulteration < 0.15 else "✗"],
            ["Bacteria Count", f"{test.bacteria_count}k CFU/ml", "< 100k",   "✓" if test.bacteria_count < 100 else "✗"],
        ]
        table = Table(data, colWidths=[5 * cm, 4 * cm, 4 * cm, 3 * cm])
        table.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, 0), colors.HexColor("#1D9E75")),
            ("TEXTCOLOR",    (0, 0), (-1, 0), colors.white),
            ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",     (0, 0), (-1, 0), 11),
            ("GRID",         (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("FONTSIZE",     (0, 1), (-1, -1), 10),
            ("ALIGN",        (1, 0), (-1, -1), "CENTER"),
        ]))
        story.append(table)
        story.append(Spacer(1, 0.5 * cm))

        # Issues
        if reasons:
            story.append(Paragraph("Issues Detected:", styles["Heading3"]))
            for r in reasons:
                story.append(Paragraph(f"• {r}", styles["Normal"]))
            story.append(Spacer(1, 0.3 * cm))

        # Footer
        story.append(Paragraph(
            f"Test ID: {test.id}  |  Tested: {test.tested_at.strftime('%d %b %Y %H:%M') if test.tested_at else 'N/A'}",
            styles["Normal"]
        ))
        story.append(Paragraph(
            "Screening only. This report is not a laboratory result or regulatory certification.",
            styles["Normal"],
        ))
        doc.build(story)
        return filename

    except ImportError:
        return None


# ── Routes ────────────────────────────────────────────────────────────────────
@router.post("/test", summary="Screen milk readings and generate a report")
def run_milk_test(
    payload: MilkTestInput,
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
    verdict, purity_score, reasons = classify_milk(payload)

    test = MilkTest(
        cattle_id      = payload.cattle_id,
        fat_percent    = payload.fat_percent,
        snf_percent    = payload.snf_percent,
        ph_level       = payload.ph_level,
        temperature    = payload.temperature,
        adulteration   = payload.adulteration,
        bacteria_count = payload.bacteria_count,
        verdict        = verdict,
        purity_score   = purity_score,
        farm_id        = user.farm_id,
    )
    db.add(test)
    db.commit()
    db.refresh(test)

    cert_path = generate_certificate(test, reasons)
    if cert_path:
        test.certificate_path = cert_path
        db.commit()

    return {
        "test_id":       test.id,
        "verdict":       verdict,
        "purity_score":  purity_score,
        "issues":        reasons,
        "certificate":   f"/api/milk/certificate/{test.id}" if cert_path else None,
        "message": (
            "Readings are within configured screening ranges; this is not a laboratory result."
            if verdict == "pass"
            else "One or more readings are outside screening ranges; arrange an appropriate follow-up test."
        ),
    }


@router.get("/certificate/{test_id}", summary="Download PDF certificate")
def download_certificate(
    test_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    test = db.query(MilkTest).filter(
        MilkTest.id == test_id,
        MilkTest.farm_id == user.farm_id,
    ).first()
    if not test:
        raise HTTPException(404, "Test not found")
    if not test.certificate_path or not os.path.exists(test.certificate_path):
        raise HTTPException(404, "Certificate not generated yet")
    return FileResponse(
        test.certificate_path,
        media_type="application/pdf",
        filename=f"milk_certificate_{test_id}.pdf",
    )


@router.get("/tests", summary="All milk tests")
def list_tests(
    cattle_id: Optional[int] = None,
    verdict: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MilkTest).filter(MilkTest.farm_id == user.farm_id)
    if cattle_id:
        q = q.filter(MilkTest.cattle_id == cattle_id)
    if verdict:
        q = q.filter(MilkTest.verdict == verdict)
    return q.order_by(MilkTest.tested_at.desc()).all()


@router.get("/stats", summary="Milk quality summary stats")
def milk_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tests = db.query(MilkTest).filter(MilkTest.farm_id == user.farm_id).all()
    if not tests:
        return {"total": 0, "pass_rate": 0, "avg_purity": 0}
    passed = [t for t in tests if t.verdict == "pass"]
    avg_purity = sum(t.purity_score for t in tests) / len(tests)
    return {
        "total":       len(tests),
        "passed":      len(passed),
        "failed":      len(tests) - len(passed),
        "pass_rate":   round(len(passed) / len(tests) * 100, 1),
        "avg_purity":  round(avg_purity, 1),
    }