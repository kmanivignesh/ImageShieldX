import pytest
from backend.app.services.rule_engine import rule_engine
from backend.app.services.privacy_service import privacy_service
from backend.app.services.ocr_service import ocr_service

def test_ocr_sensitive_masking():
    raw_aadhaar = "Applicant UID: 2345 6789 0123 on record"
    masked = ocr_service.mask_sensitive_text(raw_aadhaar)
    assert "2345 6789" not in masked
    assert "XXXX XXXX 0123" in masked

    raw_pan = "PAN Number: ABCDE1234F"
    masked_pan = ocr_service.mask_sensitive_text(raw_pan)
    assert "ABCDE" not in masked_pan
    assert "XXXXX1234F" in masked_pan

    noisy_pan = "BLAPTO864M"
    assert ocr_service.normalize_id_digits(noisy_pan) == "BLAPT0864M"
    assert ocr_service.mask_sensitive_text(noisy_pan) == "XXXXX0864M"


def test_bare_date_and_noisy_pan_roi_detection():
    import numpy as np
    from backend.app.services.roi_service import roi_service

    img = np.ones((200, 320, 3), dtype=np.uint8) * 240
    ocr_items = [
        {"text": "BLAPTO864M", "confidence": 0.91, "bbox": [40, 40, 180, 65], "masked_text": "XXXXX0864M"},
        {"text": "01/01/1965", "confidence": 0.95, "bbox": [40, 90, 150, 115], "masked_text": "01/01/1965"}
    ]
    rois = roi_service.detect_rois(img, {"detected": False}, ocr_items)
    types = {r["roi_type"]: r["privacy_level"] for r in rois}
    assert types.get("ID_NUMBER") == "CRITICAL"
    assert types.get("DATE_FIELD") == "HIGH"

def test_privacy_policy_filtering():
    roi_crit = {"id": "ROI-01", "privacy_level": "CRITICAL"}
    roi_high = {"id": "ROI-02", "privacy_level": "HIGH"}
    roi_med = {"id": "ROI-03", "privacy_level": "MEDIUM"}
    roi_low = {"id": "ROI-04", "privacy_level": "LOW"}

    # Standard policy protects HIGH and CRITICAL
    assert privacy_service.should_encrypt(roi_crit, "standard") is True
    assert privacy_service.should_encrypt(roi_high, "standard") is True
    assert privacy_service.should_encrypt(roi_med, "standard") is False
    assert privacy_service.should_encrypt(roi_low, "standard") is False

    # Strict policy protects MEDIUM, HIGH, and CRITICAL
    assert privacy_service.should_encrypt(roi_crit, "strict") is True
    assert privacy_service.should_encrypt(roi_high, "strict") is True
    assert privacy_service.should_encrypt(roi_med, "strict") is True
    assert privacy_service.should_encrypt(roi_low, "strict") is False

    # Minimal policy protects strictly CRITICAL
    assert privacy_service.should_encrypt(roi_crit, "minimal") is True
    assert privacy_service.should_encrypt(roi_high, "minimal") is False

    # All policy protects LOW, MEDIUM, HIGH, and CRITICAL
    assert privacy_service.should_encrypt(roi_crit, "all") is True
    assert privacy_service.should_encrypt(roi_high, "all") is True
    assert privacy_service.should_encrypt(roi_med, "all") is True
    assert privacy_service.should_encrypt(roi_low, "all") is True

def test_rule_engine_findings():
    quality = {"is_blurry": True, "blur_score": 42.0, "is_glare_excessive": False, "is_low_res": False}
    doc_det = {"document_class": "pan", "confidence": 0.95}
    rois = [{"roi_type": "ID_NUMBER", "privacy_level": "CRITICAL"}]
    ocr_items = [{"text": "ABCDE1234F", "confidence": 0.9}]

    findings = rule_engine.evaluate(quality, doc_det, rois, ocr_items)
    rule_ids = [f["rule_id"] for f in findings]

    assert "IMG_BLUR_DETECTED" in rule_ids
    assert "PRIVACY_CRITICAL_EXPOSURE" in rule_ids
