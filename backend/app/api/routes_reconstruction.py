import json
from typing import Optional
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from backend.app.config import PREVIEWS_DIR
from backend.app.database.session import get_db
from backend.app.database.models import ProtectedPackageRecord, AnalysisRecord
from backend.app.schemas.schemas import DecryptReconstructRequest
from backend.app.services.reconstruction_service import reconstruction_service
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/api/reconstruct", tags=["Decryption & Image Reconstruction"])


def _finalize_reconstruction_response(
    package_id: str,
    analysis_id: str,
    original_sha256: str,
    res: dict,
    db: Session
) -> dict:
    if not res["success"]:
        audit_service.log_event(
            event_type="RECONSTRUCTION_BLOCKED",
            description=f"Decryption/Reconstruction blocked for package {package_id}: {res['message']}",
            severity="ALERT",
            analysis_id=analysis_id,
            package_id=package_id,
            details={"status": res["status"], "reason": res["message"]}
        )
        return {
            "package_id": package_id,
            "analysis_id": analysis_id,
            "reconstructed_image_url": None,
            "original_sha256": original_sha256,
            "reconstructed_sha256": None,
            "is_hash_match": False,
            "decrypted_roi_count": res.get("decrypted_roi_count", 0),
            "total_protected_rois": res.get("total_protected_rois", 0),
            "status": res["status"],
            "message": res["message"]
        }

    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first() if analysis_id else None
    if rec:
        rec.reconstructed_image_path = res["reconstructed_image_path"]
        rec.reconstructed_sha256 = res["reconstructed_sha256"]
        rec.status = "RECONSTRUCTED"
        for db_roi in rec.rois:
            if db_roi.is_encrypted:
                db_roi.encryption_status = "DECRYPTED"
        db.commit()

    audit_service.log_event(
        event_type="IMAGE_RECONSTRUCTED",
        description=f"Successfully decrypted {res['decrypted_roi_count']} ROIs for package {package_id}. Lossless match verified: {res['is_hash_match']}.",
        severity="INFO",
        analysis_id=analysis_id,
        package_id=package_id,
        details={"sha256_match": res["is_hash_match"]}
    )

    return {
        "package_id": package_id,
        "analysis_id": analysis_id or "",
        "reconstructed_image_url": f"/storage/previews/{res['reconstructed_filename']}",
        "original_sha256": res["original_sha256"],
        "reconstructed_sha256": res["reconstructed_sha256"],
        "is_hash_match": res["is_hash_match"],
        "decrypted_roi_count": res["decrypted_roi_count"],
        "total_protected_rois": res["total_protected_rois"],
        "tampered_block_count": res.get("tampered_block_count", 0),
        "total_blocks": res.get("total_blocks", 0),
        "tamper_percentage": res.get("tamper_percentage", 0.0),
        "tamper_map": res.get("tamper_map", []),
        "image_width": res.get("image_width", 0),
        "image_height": res.get("image_height", 0),
        "status": res["status"],
        "message": res["message"]
    }


@router.post("")
def decrypt_and_reconstruct(req: DecryptReconstructRequest, db: Session = Depends(get_db)):
    """
    Executes authorized decryption of AES-256-GCM ROIs by package ID, verifies digital signature
    and authentication tags, reconstructs original image pixels, and verifies hash.
    """
    pkg = db.query(ProtectedPackageRecord).filter(ProtectedPackageRecord.id == req.package_id).first()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package record not found")

    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == pkg.analysis_id).first()
    if not rec or not rec.protected_preview_path:
        raise HTTPException(status_code=400, detail="Protected preview image not found")

    with open(pkg.package_file_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    res = reconstruction_service.verify_and_reconstruct(
        package_manifest=manifest,
        protected_image_path=rec.protected_preview_path,
        recipient_private_key_pem=req.recipient_private_key_pem,
        passphrase=req.passphrase
    )
    return _finalize_reconstruction_response(req.package_id, pkg.analysis_id, pkg.original_sha256, res, db)


@router.post("/upload")
def upload_package_and_reconstruct(
    package_file: UploadFile = File(...),
    protected_image: Optional[UploadFile] = File(None),
    recipient_private_key_pem: Optional[str] = Form(None),
    passphrase: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Accepts an uploaded .isxp package file (and optional protected preview PNG for legacy packages),
    verifies signature and AES-256-GCM payloads, and reconstructs the original image.
    """
    try:
        raw_bytes = package_file.file.read()
        manifest = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid package file. Please upload the .isxp package downloaded during protection."
        )

    if not isinstance(manifest, dict) or not manifest.get("package_id") or not manifest.get("signature_hex"):
        raise HTTPException(
            status_code=400,
            detail="Missing required ImageShieldX manifest fields in uploaded .isxp file."
        )

    package_id = str(manifest["package_id"])
    analysis_id = str(manifest.get("analysis_id") or "")
    original_sha256 = str(manifest.get("original_sha256") or "")

    protected_bytes = protected_image.file.read() if protected_image is not None else None
    fallback_preview_path = None
    if protected_bytes is None and not manifest.get("protected_preview_b64"):
        pkg_rec = db.query(ProtectedPackageRecord).filter(ProtectedPackageRecord.id == package_id).first()
        if pkg_rec:
            rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == pkg_rec.analysis_id).first()
            if rec and rec.protected_preview_path and Path(rec.protected_preview_path).exists():
                fallback_preview_path = rec.protected_preview_path
        if not fallback_preview_path:
            candidate = PREVIEWS_DIR / f"preview_{package_id}.png"
            if candidate.exists():
                fallback_preview_path = str(candidate)

    res = reconstruction_service.verify_and_reconstruct(
        package_manifest=manifest,
        protected_image_path=fallback_preview_path,
        protected_image_bytes=protected_bytes,
        recipient_private_key_pem=recipient_private_key_pem,
        passphrase=passphrase
    )
    return _finalize_reconstruction_response(package_id, analysis_id, original_sha256, res, db)
