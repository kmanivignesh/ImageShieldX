import json
import cv2
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from backend.app.database.session import get_db
from backend.app.database.models import AnalysisRecord, ProtectedPackageRecord
from backend.app.schemas.schemas import EncryptRequest
from backend.app.services.packaging_service import packaging_service
from backend.app.services.audit_service import audit_service
from backend.app.services.quality_service import quality_service
from backend.app.services.risk_service import risk_service

router = APIRouter(prefix="/api/crypto", tags=["Cryptography & Packaging"])

@router.post("/encrypt")
def encrypt_and_package(req: EncryptRequest, db: Session = Depends(get_db)):
    """
    Applies adaptive AES-256-GCM selective encryption to sensitive ROIs,
    wraps session DEK with X25519 ECDH, signs manifest with ECDSA,
    and returns protected image preview & package identifiers.
    """
    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == req.analysis_id).first()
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

    try:
        pkg_res = packaging_service.create_protected_package(
            analysis_id=rec.id,
            original_image_path=rec.original_image_path,
            rois=rois,
            policy_name=req.policy,
            custom_roi_ids=req.custom_roi_ids,
            block_size=req.block_size,
            passphrase=req.passphrase,
            recipient_public_key_pem=req.recipient_public_key_pem
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Packaging failed: {e}")

    key_mode = pkg_res["key_mode"]
    active_env = pkg_res["passphrase_envelope"] if key_mode == "passphrase" else pkg_res["key_envelope"]
    public_key_id = "argon2id-passphrase" if key_mode == "passphrase" else active_env["public_key_id"]
    ephemeral_pub_hex = "" if key_mode == "passphrase" else active_env["ephemeral_public_key_hex"]

    # Persist package record in DB
    pkg_record = ProtectedPackageRecord(
        id=pkg_res["package_id"],
        analysis_id=rec.id,
        package_file_path=pkg_res["package_file_path"],
        original_sha256=pkg_res["original_sha256"],
        protected_sha256=pkg_res["protected_sha256"],
        signature_hex=pkg_res["signature_hex"],
        key_mode=key_mode,
        public_key_id=public_key_id,
        ephemeral_public_key_hex=ephemeral_pub_hex,
        wrapped_key_hex=active_env["wrapped_key_hex"],
        nonce_hex=active_env["nonce_hex"],
        tag_hex=active_env["tag_hex"],
        block_size=req.block_size,
        total_blocks=pkg_res["total_blocks"],
        encrypted_roi_count=pkg_res["encrypted_roi_count"]
    )
    db.add(pkg_record)

    # Update analysis record
    rec.protected_preview_path = pkg_res["protected_preview_path"]
    rec.protected_sha256 = pkg_res["protected_sha256"]
    rec.status = "ENCRYPTED"

    # Update ROI encryption states in DB
    updated_by_id = {u["id"]: u for u in pkg_res["rois"]}
    for db_roi in rec.rois:
        short_id = db_roi.id.removeprefix(f"{rec.id}-")
        updated_roi = updated_by_id.get(short_id) or updated_by_id.get(db_roi.id)
        if updated_roi:
            db_roi.is_encrypted = updated_roi["is_encrypted"]
            db_roi.encryption_status = updated_roi["encryption_status"]

    # Recompute risk score with encryption applied while preserving quality/findings context
    quality = {}
    img_bgr = cv2.imread(rec.original_image_path)
    if img_bgr is not None:
        quality = quality_service.analyze_quality(img_bgr)
    findings = [{"rule_id": f.rule_id} for f in rec.findings]
    risk_info = risk_service.compute_risk_score(pkg_res["rois"], findings, quality)
    rec.privacy_risk_score = risk_info["score"]
    rec.priority_band = risk_info["priority_band"]

    db.commit()

    # Log audit event
    audit_service.log_event(
        event_type="PACKAGE_ENCRYPTED",
        description=(
            f"Generated protected package {pkg_res['package_id']} with {pkg_res['encrypted_roi_count']} "
            f"AES-256-GCM encrypted ROIs ({key_mode} key protection, dual ECDSA+Ed25519 signed)."
        ),
        severity="INFO",
        analysis_id=rec.id,
        package_id=pkg_res["package_id"],
        details={
            "encrypted_rois": pkg_res["encrypted_roi_count"],
            "total_blocks": pkg_res["total_blocks"],
            "key_mode": key_mode,
            "signature_algorithm": "ECDSA-SECP256R1+Ed25519"
        }
    )

    return {
        "package_id": pkg_res["package_id"],
        "analysis_id": rec.id,
        "protected_preview_url": f"/storage/previews/{pkg_res['preview_filename']}",
        "package_download_url": f"/api/crypto/download/{pkg_res['package_id']}",
        "original_sha256": pkg_res["original_sha256"],
        "protected_sha256": pkg_res["protected_sha256"],
        "signature_hex": pkg_res["signature_hex"],
        "ed25519_signature_hex": pkg_res["ed25519_signature_hex"],
        "key_mode": key_mode,
        "block_merkle_root": pkg_res["block_merkle_root"],
        "public_key_id": public_key_id,
        "ephemeral_public_key_hex": ephemeral_pub_hex,
        "wrapped_key_hex": active_env["wrapped_key_hex"],
        "total_blocks": pkg_res["total_blocks"],
        "encrypted_roi_count": pkg_res["encrypted_roi_count"],
        "privacy_risk_score": rec.privacy_risk_score,
        "priority_band": rec.priority_band,
        "rois": pkg_res["rois"],
        "status": "ENCRYPTED"
    }

@router.get("/package/{package_id}")
def get_package_manifest(package_id: str, db: Session = Depends(get_db)):
    pkg = db.query(ProtectedPackageRecord).filter(ProtectedPackageRecord.id == package_id).first()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package record not found")

    pkg_path = Path(pkg.package_file_path)
    if not pkg_path.exists():
        raise HTTPException(status_code=404, detail="Package file missing on storage")

    with open(pkg_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    return manifest

@router.get("/download/{package_id}")
def download_package(package_id: str, db: Session = Depends(get_db)):
    pkg = db.query(ProtectedPackageRecord).filter(ProtectedPackageRecord.id == package_id).first()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")

    pkg_path = Path(pkg.package_file_path)
    if not pkg_path.exists():
        raise HTTPException(status_code=404, detail="File missing")

    return FileResponse(
        path=str(pkg_path),
        filename=f"{package_id}.isxp",
        media_type="application/json"
    )
