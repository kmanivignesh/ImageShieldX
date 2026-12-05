import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from backend.app.database.session import get_db
from backend.app.database.models import AnalysisRecord, RoiRecord, ProtectedPackageRecord, VerificationRecord, AuditEventRecord
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/api/history", tags=["History & Audit"])

@router.get("/metrics")
def get_overview_metrics(db: Session = Depends(get_db)):
    """Computes actual real-world metrics for the Overview Dashboard."""
    total_images = db.query(AnalysisRecord).count()
    total_rois = db.query(RoiRecord).count()
    sensitive_rois = db.query(RoiRecord).filter(RoiRecord.privacy_level.in_(["HIGH", "CRITICAL"])).count()
    encrypted_rois = db.query(RoiRecord).filter(RoiRecord.is_encrypted == True).count()

    total_verifications = db.query(VerificationRecord).count()
    verified_clean = db.query(VerificationRecord).filter(VerificationRecord.verification_status == "VERIFIED").count()
    tampered_count = db.query(VerificationRecord).filter(VerificationRecord.verification_status.in_(["TAMPERED", "INVALID_SIGNATURE"])).count()

    reconstructed_count = db.query(AnalysisRecord).filter(AnalysisRecord.status == "RECONSTRUCTED").count()

    recent_events = db.query(AuditEventRecord).order_by(desc(AuditEventRecord.created_at)).limit(6).all()
    events_list = [
        {
            "id": e.id,
            "event_type": e.event_type,
            "severity": e.severity,
            "actor": e.actor,
            "description": e.description,
            "created_at": e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else ""
        }
        for e in recent_events
    ]

    return {
        "total_images": total_images,
        "total_rois": total_rois,
        "sensitive_rois": sensitive_rois,
        "encrypted_rois": encrypted_rois,
        "total_verifications": total_verifications,
        "verified_clean": verified_clean,
        "tampered_count": tampered_count,
        "reconstructed_count": reconstructed_count,
        "recent_events": events_list
    }

@router.get("/analyses")
def list_analyses(limit: int = 50, db: Session = Depends(get_db)):
    records = db.query(AnalysisRecord).order_by(desc(AnalysisRecord.created_at)).limit(limit).all()
    analysis_ids = [record.id for record in records]
    packages_by_analysis = {}
    if analysis_ids:
        packages = (
            db.query(ProtectedPackageRecord)
            .filter(ProtectedPackageRecord.analysis_id.in_(analysis_ids))
            .order_by(desc(ProtectedPackageRecord.created_at))
            .all()
        )
        for package in packages:
            packages_by_analysis.setdefault(package.analysis_id, package)

    res = []
    for r in records:
        res.append({
            "id": r.id,
            "package_id": packages_by_analysis[r.id].id if r.id in packages_by_analysis else None,
            "filename": r.filename,
            "document_class": r.document_class,
            "document_confidence": r.document_confidence,
            "privacy_risk_score": r.privacy_risk_score,
            "priority_band": r.priority_band,
            "status": r.status,
            "roi_count": len(r.rois),
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "",
            "original_image_url": f"/storage/uploads/{Path(r.original_image_path).name}" if r.original_image_path else None,
            "protected_preview_url": f"/storage/previews/{Path(r.protected_preview_path).name}" if r.protected_preview_path else None,
            "reconstructed_image_url": f"/storage/previews/{Path(r.reconstructed_image_path).name}" if r.reconstructed_image_path else None
        })
    return res

@router.delete("/analysis/{analysis_id}")
def delete_analysis(analysis_id: str, db: Session = Depends(get_db)):
    rec = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Analysis record not found")

    # Safely remove files if they exist
    files_to_remove = [
        rec.original_image_path,
        rec.protected_preview_path,
        rec.reconstructed_image_path,
        *(package.package_file_path for package in rec.packages)
    ]
    for p in files_to_remove:
        if p and Path(p).exists():
            try:
                os.remove(p)
            except OSError as exc:
                raise HTTPException(
                    status_code=500,
                    detail=f"Could not remove stored file {Path(p).name}: {exc}"
                ) from exc

    db.delete(rec)
    db.commit()

    audit_service.log_event(
        event_type="RECORD_DELETED",
        description=f"Permanently purged analysis record {analysis_id} and associated file artifacts.",
        severity="WARNING",
        analysis_id=analysis_id
    )

    return {"status": "DELETED", "analysis_id": analysis_id}
