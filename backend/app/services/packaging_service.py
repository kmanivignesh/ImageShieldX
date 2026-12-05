import base64
import json
import uuid
import cv2
import numpy as np
from pathlib import Path
from backend.app.config import PACKAGES_DIR, PREVIEWS_DIR, DEFAULT_BLOCK_SIZE
from backend.app.services.crypto_service import crypto_service, PAD_BUCKET_SIZE
from backend.app.services.tamper_service import tamper_service
from backend.app.services.privacy_service import privacy_service


class PackagingService:
    def create_protected_package(
        self,
        analysis_id: str,
        original_image_path: str,
        rois: list,
        policy_name: str = "standard",
        custom_roi_ids: list = None,
        block_size: int = DEFAULT_BLOCK_SIZE,
        packages_dir: Path = None,
        previews_dir: Path = None,
        passphrase: str = None,
        recipient_public_key_pem: str = None
    ) -> dict:
        """
        Executes selective ROI encryption and v2.0 hybrid cryptographic packaging:
        1. Identifies ROIs requiring encryption based on privacy policy
        2. Generates ephemeral 256-bit DEK
        3. Pads (ISO 7816-4) and encrypts ROI PNG crops using AES-256-GCM with AAD
        4. Renders shielded protected preview
        5. Computes 32x32 block hashes + SHA-256 Merkle root commitment
        6. Wraps DEK via Argon2id (if passphrase provided) or ephemeral X25519 ECDH + HKDF-SHA256
        7. Dual-signs canonical manifest with ECDSA SECP256R1 and Ed25519
        8. Embeds protected preview and serializes self-contained .isxp package
        """
        package_id = f"PKG-{uuid.uuid4().hex[:12].upper()}"
        img_bgr = cv2.imread(original_image_path)
        if img_bgr is None:
            raise ValueError(f"Could not read original image at {original_image_path}")

        img_h, img_w = img_bgr.shape[:2]
        protected_img = img_bgr.copy()

        # Generate 256-bit AES DEK
        dek = crypto_service.generate_dek()

        encrypted_rois = []
        updated_rois = []

        for roi in rois:
            roi_copy = dict(roi)
            need_encrypt = privacy_service.should_encrypt(roi, policy_name, custom_roi_ids)

            if need_encrypt and roi["roi_type"] != "DOCUMENT_BOUNDARY":
                bbox = roi["bbox"]
                bx1, by1, bx2, by2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]

                roi_pixels = img_bgr[by1:by2, bx1:bx2]
                if roi_pixels.size > 0:
                    success, png_bytes = cv2.imencode('.png', roi_pixels)
                    if not success:
                        raise RuntimeError(f"Failed to encode ROI {roi['id']} to PNG")

                    aad = {
                        "package_id": package_id,
                        "roi_id": roi["id"],
                        "roi_type": roi["roi_type"],
                        "bbox": [bx1, by1, bx2, by2],
                        "width": int(bx2 - bx1),
                        "height": int(by2 - by1),
                        "pad_bucket": PAD_BUCKET_SIZE
                    }

                    enc_result = crypto_service.encrypt_roi_bytes(png_bytes.tobytes(), dek, aad, padded=True)

                    encrypted_rois.append({
                        "roi_id": roi["id"],
                        "roi_type": roi["roi_type"],
                        "bbox": bbox,
                        "aad": aad,
                        "nonce_hex": enc_result["nonce_hex"],
                        "ciphertext_hex": enc_result["ciphertext_hex"],
                        "tag_hex": enc_result["tag_hex"]
                    })

                    self._render_shield_mask(protected_img, bx1, by1, bx2, by2, roi["roi_type"])

                    roi_copy["is_encrypted"] = True
                    roi_copy["encryption_status"] = "ENCRYPTED"
            else:
                roi_copy["is_encrypted"] = False
                roi_copy["encryption_status"] = "PLAINTEXT"

            updated_rois.append(roi_copy)

        # Save protected preview image
        target_previews_dir = Path(previews_dir) if previews_dir else PREVIEWS_DIR
        target_packages_dir = Path(packages_dir) if packages_dir else PACKAGES_DIR
        target_previews_dir.mkdir(parents=True, exist_ok=True)
        target_packages_dir.mkdir(parents=True, exist_ok=True)

        preview_filename = f"preview_{package_id}.png"
        preview_path = target_previews_dir / preview_filename
        cv2.imwrite(str(preview_path), protected_img)

        # Calculate digests (file SHA-256 + canonical BGR pixel-matrix SHA-256)
        original_sha256 = crypto_service.sha256_file(original_image_path)
        original_pixel_sha256 = crypto_service.sha256_bytes(np.ascontiguousarray(img_bgr).tobytes())
        protected_sha256 = crypto_service.sha256_file(str(preview_path))

        # Compute block hashes & Merkle tree root commitment
        block_hashes = tamper_service.compute_block_hashes(protected_img, block_size)
        block_merkle_root = tamper_service.compute_merkle_root(block_hashes)

        # Protect DEK with either Argon2id passphrase lock or X25519 ECDH
        clean_passphrase = passphrase.strip() if passphrase else ""
        clean_recip_pem = recipient_public_key_pem.strip() if recipient_public_key_pem else None
        if clean_passphrase:
            key_mode = "passphrase"
            key_envelope = None
            passphrase_envelope = crypto_service.protect_session_key_with_passphrase(dek, clean_passphrase)
            public_key_id = "argon2id-passphrase"
        else:
            key_mode = "x25519"
            key_envelope = crypto_service.protect_session_key(dek, clean_recip_pem)
            passphrase_envelope = None
            public_key_id = key_envelope["public_key_id"]

        # Build security manifest (v2.0.0)
        manifest = {
            "package_id": package_id,
            "analysis_id": analysis_id,
            "version": "2.0.0",
            "policy": policy_name,
            "key_mode": key_mode,
            "original_sha256": original_sha256,
            "original_pixel_sha256": original_pixel_sha256,
            "protected_sha256": protected_sha256,
            "image_dimensions": {"width": img_w, "height": img_h},
            "block_size": block_size,
            "total_blocks": len(block_hashes),
            "block_merkle_root": block_merkle_root,
            "block_hashes": block_hashes,
            "key_envelope": key_envelope,
            "passphrase_envelope": passphrase_envelope,
            "encrypted_rois": encrypted_rois,
            "public_key_id": public_key_id,
            "signer_key_id": crypto_service.signer_key_id,
            "ed25519_key_id": crypto_service.ed25519_key_id
        }

        # Dual digital signatures over canonical manifest
        signature_hex = crypto_service.sign_manifest(manifest)
        ed25519_signature_hex = crypto_service.sign_manifest_ed25519(manifest)
        manifest["signature_hex"] = signature_hex
        manifest["ed25519_signature_hex"] = ed25519_signature_hex
        manifest["protected_preview_b64"] = base64.b64encode(preview_path.read_bytes()).decode("ascii")

        # Save full package JSON
        package_file_path = target_packages_dir / f"{package_id}.isxp"
        with open(package_file_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        return {
            "package_id": package_id,
            "package_file_path": str(package_file_path),
            "protected_preview_path": str(preview_path),
            "preview_filename": preview_filename,
            "original_sha256": original_sha256,
            "original_pixel_sha256": original_pixel_sha256,
            "protected_sha256": protected_sha256,
            "signature_hex": signature_hex,
            "ed25519_signature_hex": ed25519_signature_hex,
            "key_mode": key_mode,
            "block_merkle_root": block_merkle_root,
            "key_envelope": key_envelope,
            "passphrase_envelope": passphrase_envelope,
            "total_blocks": len(block_hashes),
            "encrypted_roi_count": len(encrypted_rois),
            "rois": updated_rois,
            "manifest": manifest
        }

    def _render_shield_mask(self, img: np.ndarray, x1: int, y1: int, x2: int, y2: int, roi_type: str):
        """
        Renders an opaque privacy shield strictly within [y1:y2, x1:x2]
        to preserve outer pixels for lossless reconstruction.
        """
        sub = img[y1:y2, x1:x2]
        if sub.size == 0:
            return

        sub[:] = (230, 240, 233)

        box_w = x2 - x1
        box_h = y2 - y1

        cv2.rectangle(sub, (0, 0), (box_w - 1, box_h - 1), (85, 107, 82), 2)

        if box_w >= 60 and box_h >= 20:
            label = f"[SHIELDED {roi_type[:10]}]"
            scale = 0.35 if box_w < 120 else 0.45
            cv2.putText(
                sub,
                label,
                (4, min(16, int(box_h * 0.6))),
                cv2.FONT_HERSHEY_SIMPLEX,
                scale,
                (45, 56, 36),
                1,
                cv2.LINE_AA
            )


packaging_service = PackagingService()
