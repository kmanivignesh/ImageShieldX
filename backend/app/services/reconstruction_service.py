import base64
import cv2
import numpy as np
from pathlib import Path
from backend.app.config import PREVIEWS_DIR
from backend.app.services.crypto_service import crypto_service
from backend.app.services.tamper_service import tamper_service
from cryptography.exceptions import InvalidTag


class ReconstructionService:
    def verify_and_reconstruct(
        self,
        package_manifest: dict,
        protected_image_path: str = None,
        recipient_private_key_pem: str = None,
        previews_dir: Path = None,
        protected_image_bytes: bytes = None,
        passphrase: str = None
    ) -> dict:
        """
        Executes verified authorized decryption and lossless pixel reconstruction:
        1. Validates ECDSA SECP256R1 + Ed25519 dual digital signatures
        2. Verifies block Merkle tree root commitment (when present)
        3. Recovers session DEK via Argon2id passphrase or X25519 ECDH unwrap
        4. Decrypts AES-256-GCM ROI payloads with tag & AAD authentication (+ ISO 7816-4 unpadding)
        5. Restores decrypted pixels into image matrix
        6. Verifies lossless pixel integrity against original digest
        """
        package_id = package_manifest.get("package_id")
        signature_hex = package_manifest.get("signature_hex")
        ed25519_sig_hex = package_manifest.get("ed25519_signature_hex")
        total_rois = len(package_manifest.get("encrypted_rois", []))

        # 1. Verify Dual Digital Signatures
        manifest_copy = dict(package_manifest)
        manifest_copy.pop("signature_hex", None)
        manifest_copy.pop("ed25519_signature_hex", None)
        manifest_copy.pop("protected_preview_b64", None)
        is_sig_valid = crypto_service.verify_manifest_dual(
            manifest_copy,
            signature_hex,
            ed25519_sig_hex
        )

        if not is_sig_valid:
            return {
                "success": False,
                "status": "INVALID_SIGNATURE",
                "is_signature_valid": False,
                "is_hash_match": False,
                "message": "Security Alert: Digital signature verification failed! Package metadata or ROIs have been forged or modified.",
                "reconstructed_image_path": None,
                "reconstructed_sha256": None,
                "decrypted_roi_count": 0,
                "total_protected_rois": total_rois
            }

        # 1B. Verify Merkle commitment over block hashes if present
        expected_merkle = package_manifest.get("block_merkle_root")
        if expected_merkle and "block_hashes" in package_manifest:
            actual_merkle = tamper_service.compute_merkle_root(package_manifest["block_hashes"])
            if actual_merkle != expected_merkle:
                return {
                    "success": False,
                    "status": "INVALID_MERKLE_COMMITMENT",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": "Security Alert: Block Merkle root mismatch detected.",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }

        # 2. Recover Session DEK (Passphrase Argon2id or X25519 ECDH)
        key_mode = package_manifest.get("key_mode", "x25519")
        passphrase_envelope = package_manifest.get("passphrase_envelope")
        key_envelope = package_manifest.get("key_envelope")

        if key_mode == "passphrase" or (passphrase_envelope and not key_envelope):
            clean_passphrase = passphrase.strip() if passphrase else ""
            if not clean_passphrase:
                return {
                    "success": False,
                    "status": "PASSPHRASE_REQUIRED",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": "This package is protected with an Argon2id passphrase. Enter the passphrase to decrypt.",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }
            try:
                dek = crypto_service.unwrap_session_key_with_passphrase(passphrase_envelope, clean_passphrase)
            except InvalidTag:
                return {
                    "success": False,
                    "status": "INVALID_PASSPHRASE",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": "Incorrect passphrase: Argon2id key-wrapping tag verification failed.",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }
            except Exception as e:
                return {
                    "success": False,
                    "status": "UNAUTHORIZED_KEY_ERROR",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": f"Passphrase key unwrap failed: {e}",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }
        else:
            try:
                dek = crypto_service.unwrap_session_key(
                    key_envelope,
                    recipient_private_key_pem
                )
            except Exception as e:
                return {
                    "success": False,
                    "status": "UNAUTHORIZED_KEY_ERROR",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": f"Authorization failure: Unable to unwrap session key with provided recipient credentials: {e}",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }

        # 3. Read Protected Preview (uploaded bytes -> embedded b64 -> local path)
        reconstructed_img = None
        if protected_image_bytes is not None:
            np_preview = np.frombuffer(protected_image_bytes, np.uint8)
            reconstructed_img = cv2.imdecode(np_preview, cv2.IMREAD_COLOR)
        elif package_manifest.get("protected_preview_b64"):
            try:
                embedded_bytes = base64.b64decode(package_manifest["protected_preview_b64"])
            except Exception as e:
                return {
                    "success": False,
                    "status": "IMAGE_DECODE_ERROR",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": f"Invalid embedded protected preview payload: {e}",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }

            expected_protected_sha = package_manifest.get("protected_sha256")
            if expected_protected_sha and crypto_service.sha256_bytes(embedded_bytes) != expected_protected_sha:
                return {
                    "success": False,
                    "status": "TAMPERED_PREVIEW_PAYLOAD",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": "Integrity alert: Embedded protected preview does not match signed protected_sha256 digest.",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": 0,
                    "total_protected_rois": total_rois
                }

            np_preview = np.frombuffer(embedded_bytes, np.uint8)
            reconstructed_img = cv2.imdecode(np_preview, cv2.IMREAD_COLOR)
        elif protected_image_path and Path(protected_image_path).exists():
            reconstructed_img = cv2.imread(protected_image_path)
        else:
            return {
                "success": False,
                "status": "MISSING_DATA",
                "is_signature_valid": True,
                "is_hash_match": False,
                "message": "Protected preview image is missing. Attach the protected PNG image or use a self-contained .isxp package.",
                "reconstructed_image_path": None,
                "reconstructed_sha256": None,
                "decrypted_roi_count": 0,
                "total_protected_rois": total_rois
            }

        if reconstructed_img is None:
            return {
                "success": False,
                "status": "IMAGE_DECODE_ERROR",
                "is_signature_valid": True,
                "is_hash_match": False,
                "message": "Failed to decode protected preview image matrix",
                "reconstructed_image_path": None,
                "reconstructed_sha256": None,
                "decrypted_roi_count": 0,
                "total_protected_rois": total_rois
            }

        # 3B. Check 32x32 block integrity on the protected preview before ROI decryption
        tamper_info = {
            "tampered_block_count": 0,
            "total_blocks": len(package_manifest.get("block_hashes", [])),
            "tamper_percentage": 0.0,
            "tamper_map": []
        }
        if package_manifest.get("block_hashes"):
            t_res = tamper_service.verify_tampering(reconstructed_img, package_manifest["block_hashes"])
            tamper_info = {
                "tampered_block_count": t_res["tampered_block_count"],
                "total_blocks": t_res["total_blocks"],
                "tamper_percentage": t_res["tamper_percentage"],
                "tamper_map": t_res["tamper_map"] if t_res["tampered_block_count"] > 0 else []
            }

        # 4. Decrypt and reconstruct each ROI
        encrypted_rois = package_manifest.get("encrypted_rois", [])
        decrypted_count = 0

        for item in encrypted_rois:
            try:
                is_padded = bool(item.get("aad", {}).get("pad_bucket"))
                decrypted_bytes = crypto_service.decrypt_roi_bytes(
                    ciphertext_hex=item["ciphertext_hex"],
                    nonce_hex=item["nonce_hex"],
                    tag_hex=item["tag_hex"],
                    aad_dict=item["aad"],
                    dek=dek,
                    padded=is_padded
                )

                np_arr = np.frombuffer(decrypted_bytes, np.uint8)
                roi_pixels = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

                if roi_pixels is None:
                    raise RuntimeError("Failed to decode decrypted PNG bytes")

                bbox = item["bbox"]
                bx1, by1, bx2, by2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]
                reconstructed_img[by1:by2, bx1:bx2] = roi_pixels
                decrypted_count += 1

            except InvalidTag:
                return {
                    "success": False,
                    "status": "TAMPERED_ROI_PAYLOAD",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": f"Cryptographic integrity violation: Authentication tag mismatch on ROI {item['roi_id']}. Payload altered!",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": decrypted_count,
                    "total_protected_rois": len(encrypted_rois)
                }
            except Exception as e:
                return {
                    "success": False,
                    "status": "DECRYPTION_FAILED",
                    "is_signature_valid": True,
                    "is_hash_match": False,
                    "message": f"Decryption failed on ROI {item['roi_id']}: {e}",
                    "reconstructed_image_path": None,
                    "reconstructed_sha256": None,
                    "decrypted_roi_count": decrypted_count,
                    "total_protected_rois": len(encrypted_rois)
                }

        # 5. Save Reconstructed Image
        target_previews_dir = Path(previews_dir) if previews_dir else PREVIEWS_DIR
        target_previews_dir.mkdir(parents=True, exist_ok=True)
        reconstructed_filename = f"reconstructed_{package_id}.png"
        reconstructed_path = target_previews_dir / reconstructed_filename
        cv2.imwrite(str(reconstructed_path), reconstructed_img)

        # 6. Verify SHA-256 (prefer canonical pixel-matrix hash so JPG/WebP inputs reconstruct losslessly)
        reconstructed_sha256 = crypto_service.sha256_file(str(reconstructed_path))
        original_sha256 = package_manifest.get("original_sha256")
        original_pixel_sha256 = package_manifest.get("original_pixel_sha256")
        if original_pixel_sha256:
            reconstructed_pixel_sha256 = crypto_service.sha256_bytes(np.ascontiguousarray(reconstructed_img).tobytes())
            is_match = (reconstructed_pixel_sha256 == original_pixel_sha256)
        else:
            is_match = (reconstructed_sha256 == original_sha256)

        return {
            "success": True,
            "status": "RECONSTRUCTED" if is_match else "RECONSTRUCTED_PARTIAL_HASH_MISMATCH",
            "is_signature_valid": True,
            "is_hash_match": is_match,
            "message": "Authorized decryption and bit-for-bit lossless image reconstruction completed successfully!" if is_match else "Image reconstructed but original pixel hash mismatch detected.",
            "reconstructed_image_path": str(reconstructed_path),
            "reconstructed_filename": reconstructed_filename,
            "original_sha256": original_sha256,
            "reconstructed_sha256": reconstructed_sha256,
            "decrypted_roi_count": decrypted_count,
            "total_protected_rois": len(encrypted_rois),
            "tampered_block_count": tamper_info["tampered_block_count"],
            "total_blocks": tamper_info["total_blocks"],
            "tamper_percentage": tamper_info["tamper_percentage"],
            "tamper_map": tamper_info["tamper_map"],
            "image_width": int(reconstructed_img.shape[1]),
            "image_height": int(reconstructed_img.shape[0])
        }


reconstruction_service = ReconstructionService()
