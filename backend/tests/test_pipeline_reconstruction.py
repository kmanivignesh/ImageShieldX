import os
import cv2
import numpy as np
import pytest
from backend.app.services.packaging_service import packaging_service
from backend.app.services.reconstruction_service import reconstruction_service

def test_full_encryption_and_lossless_reconstruction(tmp_path):
    # 1. Create a synthetic test image with distinct RGB patterns
    img = np.zeros((200, 300, 3), dtype=np.uint8)
    img[:, :] = (240, 240, 240)  # background
    # Non-sensitive region (remains visible)
    cv2.putText(img, "PUBLIC TEXT", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    # Sensitive ROI 1 (Face)
    cv2.rectangle(img, (20, 60), (100, 160), (100, 150, 200), -1)
    # Sensitive ROI 2 (ID number)
    cv2.putText(img, "SECRET 1234 5678", (120, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 180), 2)

    test_img_path = str(tmp_path / "test_orig.png")
    cv2.imwrite(test_img_path, img)

    rois = [
        {
            "id": "ROI-01",
            "roi_type": "FACE_PORTRAIT",
            "bbox": {"x1": 20, "y1": 60, "x2": 100, "y2": 160},
            "detection_method": "haar_cascade",
            "confidence": 0.95,
            "privacy_level": "CRITICAL"
        },
        {
            "id": "ROI-02",
            "roi_type": "ID_NUMBER",
            "bbox": {"x1": 115, "y1": 80, "x2": 280, "y2": 120},
            "detection_method": "ocr_pattern_match",
            "confidence": 0.98,
            "privacy_level": "CRITICAL"
        }
    ]

    # 2. Package and selectively encrypt
    pkg = packaging_service.create_protected_package(
        analysis_id="TEST-ANL-001",
        original_image_path=test_img_path,
        rois=rois,
        policy_name="standard",
        packages_dir=tmp_path,
        previews_dir=tmp_path
    )

    assert pkg["encrypted_roi_count"] == 2
    assert os.path.exists(pkg["protected_preview_path"])

    # 3. Verify and authorized decrypt + reconstruct
    recon_res = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        protected_image_path=pkg["protected_preview_path"],
        previews_dir=tmp_path
    )

    assert recon_res["success"] is True
    assert recon_res["is_signature_valid"] is True
    assert recon_res["decrypted_roi_count"] == 2
    assert recon_res["is_hash_match"] is True
    assert recon_res["reconstructed_sha256"] == pkg["original_sha256"]


def test_jpeg_encryption_and_lossless_pixel_reconstruction(tmp_path):
    img = np.zeros((200, 300, 3), dtype=np.uint8)
    img[:, :] = (235, 240, 238)
    cv2.putText(img, "PUBLIC HEADER", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.rectangle(img, (25, 70), (110, 170), (120, 140, 180), -1)

    test_jpg_path = str(tmp_path / "test_orig.jpg")
    cv2.imwrite(test_jpg_path, img, [cv2.IMWRITE_JPEG_QUALITY, 92])

    rois = [
        {
            "id": "ROI-01",
            "roi_type": "FACE_PORTRAIT",
            "bbox": {"x1": 25, "y1": 70, "x2": 110, "y2": 170},
            "detection_method": "haar_cascade",
            "confidence": 0.95,
            "privacy_level": "CRITICAL"
        }
    ]

    pkg = packaging_service.create_protected_package(
        analysis_id="TEST-ANL-JPG",
        original_image_path=test_jpg_path,
        rois=rois,
        policy_name="standard",
        packages_dir=tmp_path,
        previews_dir=tmp_path
    )

    recon_res = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        protected_image_path=pkg["protected_preview_path"],
        previews_dir=tmp_path
    )

    assert recon_res["success"] is True
    assert recon_res["is_signature_valid"] is True
    assert recon_res["decrypted_roi_count"] == 1
    assert recon_res["is_hash_match"] is True

    # Also verify self-contained manifest reconstruction (no file path needed)
    recon_self_contained = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        previews_dir=tmp_path
    )
    assert recon_self_contained["success"] is True
    assert recon_self_contained["is_hash_match"] is True
    assert recon_self_contained["decrypted_roi_count"] == 1


def test_passphrase_locked_package_roundtrip(tmp_path):
    img = np.ones((180, 260, 3), dtype=np.uint8) * 240
    cv2.rectangle(img, (20, 40), (100, 120), (50, 90, 140), -1)
    img_path = str(tmp_path / "secret.jpg")
    cv2.imwrite(img_path, img)

    rois = [
        {
            "id": "ROI-01",
            "roi_type": "FACE_PORTRAIT",
            "bbox": {"x1": 20, "y1": 40, "x2": 100, "y2": 120},
            "detection_method": "haar_cascade",
            "confidence": 0.95,
            "privacy_level": "CRITICAL"
        }
    ]

    pkg = packaging_service.create_protected_package(
        analysis_id="TEST-PASS-01",
        original_image_path=img_path,
        rois=rois,
        policy_name="standard",
        packages_dir=tmp_path,
        previews_dir=tmp_path,
        passphrase="my-secret-passphrase"
    )
    assert pkg["key_mode"] == "passphrase"
    assert pkg["manifest"]["key_envelope"] is None
    assert pkg["manifest"]["passphrase_envelope"]["kdf"] == "Argon2id"

    missing = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        previews_dir=tmp_path
    )
    assert missing["success"] is False
    assert missing["status"] == "PASSPHRASE_REQUIRED"

    wrong = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        previews_dir=tmp_path,
        passphrase="wrong"
    )
    assert wrong["success"] is False
    assert wrong["status"] == "INVALID_PASSPHRASE"

    ok = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        previews_dir=tmp_path,
        passphrase="my-secret-passphrase"
    )
    assert ok["success"] is True
    assert ok["is_hash_match"] is True
    assert ok["decrypted_roi_count"] == 1


def test_tampered_external_preview_reports_block_localization(tmp_path):
    from backend.app.services.tamper_service import tamper_service

    img = np.ones((160, 240, 3), dtype=np.uint8) * 235
    cv2.rectangle(img, (20, 30), (90, 100), (60, 100, 150), -1)
    img_path = str(tmp_path / "clean.png")
    cv2.imwrite(img_path, img)

    rois = [
        {
            "id": "ROI-01",
            "roi_type": "FACE_PORTRAIT",
            "bbox": {"x1": 20, "y1": 30, "x2": 90, "y2": 100},
            "detection_method": "haar_cascade",
            "confidence": 0.95,
            "privacy_level": "CRITICAL"
        }
    ]
    pkg = packaging_service.create_protected_package(
        analysis_id="TEST-TMP-LOC",
        original_image_path=img_path,
        rois=rois,
        policy_name="standard",
        packages_dir=tmp_path,
        previews_dir=tmp_path
    )

    preview_bgr = cv2.imread(pkg["protected_preview_path"])
    tampered_bgr = tamper_service.simulate_image_tamper(preview_bgr, target_x=150, target_y=80, size=32)
    _, tampered_bytes = cv2.imencode(".png", tampered_bgr)

    recon = reconstruction_service.verify_and_reconstruct(
        package_manifest=pkg["manifest"],
        protected_image_bytes=tampered_bytes.tobytes(),
        previews_dir=tmp_path
    )
    assert recon["success"] is True
    assert recon["is_hash_match"] is False
    assert recon["tampered_block_count"] >= 1
    assert len(recon["tamper_map"]) == recon["total_blocks"]
