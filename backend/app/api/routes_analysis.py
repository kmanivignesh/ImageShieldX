import io
import os
import uuid
import shutil
import cv2
from pathlib import Path
from PIL import Image, ImageOps
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.config import UPLOADS_DIR, SAMPLE_DATA_DIR
from backend.app.database.session import get_db
from backend.app.database.models import AnalysisRecord, RoiRecord, RuleFindingRecord
from backend.app.schemas.schemas import UpdateRoisRequest
from backend.app.services.model_service import model_service
from backend.app.services.quality_service import quality_service
from backend.app.services.ocr_service import ocr_service
from backend.app.services.roi_service import roi_service
from backend.app.services.rule_engine import rule_engine
from backend.app.services.risk_service import risk_service
from backend.app.services.crypto_service import crypto_service
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/api/analyze", tags=["Analysis"])


def _strip_exif_and_save(file_bytes: bytes, dest_path: Path, ext: str):
    """
    Applies EXIF orientation cleanly and re-encodes pixel data without EXIF/GPS/camera metadata.
    Falls back to writing raw bytes if PIL cannot decode the buffer.
    """
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            clean_img = ImageOps.exif_transpose(img)
            fmt_map = {
                ".jpg": "JPEG",
                ".jpeg": "JPEG",
                ".png": "PNG",
                ".bmp": "BMP",
                ".webp": "WEBP",
            }
            target_fmt = fmt_map.get(ext, "PNG")
            if target_fmt == "JPEG" and clean_img.mode not in ("RGB", "L"):
                clean_img = clean_img.convert("RGB")
            save_kwargs = {"quality": 95} if target_fmt == "JPEG" else {}
            clean_img.save(dest_path, format=target_fmt, **save_kwargs)
            return
    except Exception:
        pass

    with open(dest_path, "wb") as buffer:
        buffer.write(file_bytes)

@router.get("/samples")
def list_samples():
    """Lists available sample KYC identity cards for instant evaluation."""
    samples = []
    if SAMPLE_DATA_DIR.exists():
        for f in os.listdir(SAMPLE_DATA_DIR):
            if f.endswith(('.jpg', '.jpeg', '.png')):
                doc_type = f.replace("sample_", "").split(".")[0].replace("_", "-")
                samples.append({
                    "filename": f,
                    "doc_type": doc_type,
                    "path": f"/sample_data/{f}"
                })
    return samples

@router.post("/sample/{sample_name}")
def analyze_sample(sample_name: str, db: Session = Depends(get_db)):
    """Runs analysis pipeline on a built-in sample identity card."""
    safe_sample = Path(sample_name).name
    sample_file = SAMPLE_DATA_DIR / safe_sample
    if not sample_file.exists():
        # Try finding with sample_ prefix
        sample_file = SAMPLE_DATA_DIR / f"sample_{safe_sample}.jpg"
        if not sample_file.exists():
            raise HTTPException(status_code=404, detail="Sample card not found")

    analysis_id = f"ANL-{uuid.uuid4().hex[:8].upper()}"
    dest_path = UPLOADS_DIR / f"{analysis_id}_{sample_file.name}"
    shutil.copy2(sample_file, dest_path)

    return _run_analysis_pipeline(analysis_id, str(dest_path), sample_file.name, db)

@router.post("/upload")
def upload_and_analyze(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Uploads and analyzes an identity document image.
    Uses plain def (not async) so FastAPI runs it in a thread pool,
    preventing the heavy EasyOCR/YOLO inference from blocking the event loop.
    """
    original_name = Path(file.filename or "upload.jpg").name
    allowed_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    ext = Path(original_name).suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail="Unsupported image format. Use JPG, PNG, BMP, or WebP.")

    analysis_id = f"ANL-{uuid.uuid4().hex[:8].upper()}"
    safe_filename = f"{analysis_id}_{original_name}"
    file_path = UPLOADS_DIR / safe_filename

    # Strip EXIF/GPS metadata and save clean image bytes to disk
    file_bytes = file.file.read()
    _strip_exif_and_save(file_bytes, file_path, ext)

    return _run_analysis_pipeline(analysis_id, str(file_path), original_name, db)


@router.put("/{analysis_id}/rois")
def update_analysis_rois(analysis_id: str, req: UpdateRoisRequest, db: Session = Depends(get_db)):
    """Persists user-drawn or edited ROI regions on an existing analysis record."""
    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Analysis record not found")

    db.query(RoiRecord).filter(RoiRecord.analysis_id == analysis_id).delete()

    cleaned_rois = []
    for idx, r in enumerate(req.rois, start=1):
        x1 = max(0, min(r.bbox.x1, max(0, rec.width - 1)))
        y1 = max(0, min(r.bbox.y1, max(0, rec.height - 1)))
        x2 = max(x1 + 1, min(r.bbox.x2, rec.width))
        y2 = max(y1 + 1, min(r.bbox.y2, rec.height))
        short_id = r.id or f"ROI-{idx:02d}"
        db_roi = RoiRecord(
            id=f"{analysis_id}-{short_id}",
            analysis_id=analysis_id,
            roi_type=r.roi_type,
            bbox_x1=x1,
            bbox_y1=y1,
            bbox_x2=x2,
            bbox_y2=y2,
            detection_method=r.detection_method,
            confidence=r.confidence,
            ocr_text=r.ocr_text,
            privacy_level=r.privacy_level,
            explanation=r.explanation,
            is_encrypted=r.is_encrypted,
            encryption_status=r.encryption_status
        )
        db.add(db_roi)
        cleaned_rois.append({
            "id": short_id,
            "roi_type": r.roi_type,
            "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
            "detection_method": r.detection_method,
            "confidence": r.confidence,
            "ocr_text": r.ocr_text,
            "privacy_level": r.privacy_level,
            "explanation": r.explanation,
            "is_encrypted": r.is_encrypted,
            "encryption_status": r.encryption_status
        })

    quality = {}
    if rec.original_image_path and Path(rec.original_image_path).exists():
        img_bgr = cv2.imread(rec.original_image_path)
        if img_bgr is not None:
            quality = quality_service.analyze_quality(img_bgr)
    findings = [{"rule_id": f.rule_id} for f in rec.findings]
    risk_info = risk_service.compute_risk_score(cleaned_rois, findings, quality)
    rec.privacy_risk_score = risk_info["score"]
    rec.priority_band = risk_info["priority_band"]
    db.commit()

    audit_service.log_event(
        event_type="ROI_EDITED",
        description=f"Updated ROI selection for {analysis_id} ({len(cleaned_rois)} total regions).",
        severity="INFO",
        analysis_id=analysis_id,
        details={"roi_count": len(cleaned_rois), "risk_band": rec.priority_band}
    )

    return get_analysis(analysis_id, db)

@router.get("/{analysis_id}")
def get_analysis(analysis_id: str, db: Session = Depends(get_db)):
    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Analysis record not found")

    rois = [
        {
            "id": r.id.removeprefix(f"{rec.id}-"),
            "roi_type": r.roi_type,
            "bbox": {"x1": r.bbox_x1, "y1": r.bbox_y1, "x2": r.bbox_x2, "y2": r.bbox_y2},
            "detection_method": r.detection_method,
            "confidence": r.confidence,
            "ocr_text": r.ocr_text,
            "privacy_level": r.privacy_level,
            "explanation": r.explanation,
            "is_encrypted": r.is_encrypted,
            "encryption_status": r.encryption_status
        }
        for r in rec.rois
    ]

    findings = [
        {
            "rule_id": f.rule_id,
            "rule_name": f.rule_name,
            "severity": f.severity,
            "evidence": f.evidence,
            "explanation": f.explanation,
            "recommended_action": f.recommended_action
        }
        for f in rec.findings
    ]

    quality = {
        "width": rec.width,
        "height": rec.height,
        "megapixels": round((rec.width * rec.height) / 1_000_000.0, 3),
        "blur_score": 0.0,
        "is_blurry": False,
        "brightness": 0.0,
        "contrast": 0.0,
        "glare_pct": 0.0,
        "is_glare_excessive": False,
        "is_low_res": False
    }
    if rec.original_image_path and Path(rec.original_image_path).exists():
        img_bgr = cv2.imread(rec.original_image_path)
        if img_bgr is not None:
            quality = quality_service.analyze_quality(img_bgr)

    latest_package = sorted(rec.packages, key=lambda p: p.created_at or 0, reverse=True)[0] if rec.packages else None
    band_actions = risk_service.action_policies.get("policies", {}).get(rec.priority_band, {}).get("actions", [])

    return {
        "analysis_id": rec.id,
        "package_id": latest_package.id if latest_package else None,
        "filename": rec.filename,
        "original_image_url": f"/storage/uploads/{Path(rec.original_image_path).name}",
        "protected_preview_url": f"/storage/previews/{Path(rec.protected_preview_path).name}" if rec.protected_preview_path else None,
        "reconstructed_image_url": f"/storage/previews/{Path(rec.reconstructed_image_path).name}" if rec.reconstructed_image_path else None,
        "width": rec.width,
        "height": rec.height,
        "document_class": rec.document_class,
        "document_confidence": rec.document_confidence,
        "inference_time_ms": 0.0,
        "privacy_risk_score": rec.privacy_risk_score,
        "priority_band": rec.priority_band,
        "original_sha256": rec.original_sha256,
        "protected_sha256": rec.protected_sha256,
        "reconstructed_sha256": rec.reconstructed_sha256,
        "status": rec.status,
        "quality": quality,
        "rois": rois,
        "findings": findings,
        "recommended_actions": band_actions,
        "is_simulated": rec.is_simulated
    }

def _run_analysis_pipeline(analysis_id: str, file_path: str, original_filename: str, db: Session):
    # 1. Read Image
    img_bgr = cv2.imread(file_path)
    if img_bgr is None:
        raise HTTPException(status_code=400, detail="Invalid image file")

    h, w = img_bgr.shape[:2]

    # 2. Compute Original SHA-256
    original_sha256 = crypto_service.sha256_file(file_path)

    # 3. Assess Image Quality
    quality = quality_service.analyze_quality(img_bgr)

    # 4. YOLO Document Detection
    doc_det = model_service.predict_document(file_path)

    # 5. EasyOCR Text Recognition
    ocr_items = ocr_service.extract_text(img_bgr)

    # 6. Multi-modal Sensitive ROI Extraction
    rois = roi_service.detect_rois(img_bgr, doc_det, ocr_items)

    # 7. Evaluate Declarative Rules
    findings = rule_engine.evaluate(quality, doc_det, rois, ocr_items)

    # 8. Compute Explainable Privacy Risk Score
    risk_info = risk_service.compute_risk_score(rois, findings, quality)

    # 9. Persist to Database
    analysis_record = AnalysisRecord(
        id=analysis_id,
        filename=original_filename,
        original_image_path=file_path,
        width=w,
        height=h,
        document_class=doc_det.get("document_class", "unknown"),
        document_confidence=doc_det.get("confidence", 0.0),
        privacy_risk_score=risk_info["score"],
        priority_band=risk_info["priority_band"],
        original_sha256=original_sha256,
        status="ANALYZED"
    )
    db.add(analysis_record)

    for r in rois:
        roi_rec = RoiRecord(
            id=f"{analysis_id}-{r['id']}",
            analysis_id=analysis_id,
            roi_type=r["roi_type"],
            bbox_x1=r["bbox"]["x1"],
            bbox_y1=r["bbox"]["y1"],
            bbox_x2=r["bbox"]["x2"],
            bbox_y2=r["bbox"]["y2"],
            detection_method=r["detection_method"],
            confidence=r["confidence"],
            ocr_text=r.get("ocr_text"),
            privacy_level=r["privacy_level"],
            explanation=r["explanation"],
            is_encrypted=False,
            encryption_status="PLAINTEXT"
        )
        db.add(roi_rec)

    for f in findings:
        f_rec = RuleFindingRecord(
            analysis_id=analysis_id,
            rule_id=f.get("rule_id", "RULE_UNKNOWN"),
            rule_name=f.get("rule_name", "Quality Finding"),
            severity=f.get("severity", "MEDIUM"),
            evidence=f.get("evidence"),
            explanation=f.get("explanation"),
            recommended_action=f.get("recommended_action")
        )
        db.add(f_rec)

    db.commit()

    # 10. Audit Logging
    audit_service.log_event(
        event_type="IMAGE_ANALYSIS",
        description=f"Analyzed {original_filename}: detected {doc_det.get('document_class')} with {len(rois)} ROIs. Risk: {risk_info['score']}/100.",
        severity="INFO",
        analysis_id=analysis_id,
        details={
            "document_class": doc_det.get("document_class"),
            "confidence": doc_det.get("confidence"),
            "roi_count": len(rois),
            "quality_blur": quality["blur_score"],
            "risk_band": risk_info["priority_band"]
        }
    )

    return {
        "analysis_id": analysis_id,
        "package_id": None,
        "filename": original_filename,
        "original_image_url": f"/storage/uploads/{Path(file_path).name}",
        "protected_preview_url": None,
        "reconstructed_image_url": None,
        "width": w,
        "height": h,
        "document_class": doc_det.get("document_class", "unknown"),
        "document_confidence": doc_det.get("confidence", 0.0),
        "inference_time_ms": doc_det.get("inference_time_ms", 0.0),
        "privacy_risk_score": risk_info["score"],
        "priority_band": risk_info["priority_band"],
        "original_sha256": original_sha256,
        "status": "ANALYZED",
        "quality": quality,
        "rois": rois,
        "findings": findings,
        "recommended_actions": risk_info["actions"],
        "is_simulated": False
    }
