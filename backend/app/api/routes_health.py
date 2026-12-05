from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.app.database.session import get_db
from backend.app.database.models import AnalysisRecord, ProtectedPackageRecord
from backend.app.services.model_service import model_service
from backend.app.services.ocr_service import ocr_service
from backend.app.services.crypto_service import crypto_service
from backend.app.services.audit_service import audit_service
from backend.app.config import STORAGE_DIR

router = APIRouter(prefix="/api/health", tags=["Health & Status"])

@router.get("")
def health_check():
    return {"status": "ok", "framework": "ImageShieldX"}

@router.get("/status")
def system_status(db: Session = Depends(get_db)):
    active_analyses = db.query(AnalysisRecord).count()
    packages_count = db.query(ProtectedPackageRecord).count()

    keys_info = crypto_service.get_public_keys_info()

    return {
        "yolo_model_loaded": model_service.is_ready(),
        "yolo_checkpoint_path": model_service.checkpoint_path,
        "yolo_classes": model_service.get_classes_list(),
        "device": model_service.device,
        "cuda_available": (model_service.device == "cuda"),
        "easyocr_ready": ocr_service.is_ready(),
        "key_pairs_ready": (crypto_service.recipient_public_key is not None),
        "storage_healthy": STORAGE_DIR.exists(),
        "active_analyses_count": active_analyses,
        "packages_count": packages_count,
        "audit_chain": audit_service.verify_chain(),
        "keys": keys_info
    }
