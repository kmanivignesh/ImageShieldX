import hashlib
import cv2
import numpy as np

class TamperService:
    @staticmethod
    def compute_block_hashes(image_bgr: np.ndarray, block_size: int = 32) -> list:
        """
        Divides image into deterministic row-major NxN blocks and computes SHA-256 for each.
        Boundary blocks that extend past width/height are clipped to exact remaining dimensions.
        """
        h, w = image_bgr.shape[:2]
        blocks = []

        for y in range(0, h, block_size):
            bw_h = min(block_size, h - y)
            for x in range(0, w, block_size):
                bw_w = min(block_size, w - x)
                block_pixels = image_bgr[y:y + bw_h, x:x + bw_w]
                # Ensure C-contiguous bytes
                block_bytes = np.ascontiguousarray(block_pixels).tobytes()
                digest = hashlib.sha256(block_bytes).hexdigest()

                blocks.append({
                    "x": x,
                    "y": y,
                    "w": bw_w,
                    "h": bw_h,
                    "digest": digest
                })

        return blocks

    @staticmethod
    def compute_merkle_root(blocks: list) -> str:
        """
        Computes a domain-separated SHA-256 Merkle root committing to all block coordinates and digests.
        """
        if not blocks:
            return hashlib.sha256(b"").hexdigest()

        level = [
            hashlib.sha256(b"\x00" + f"{b['x']}:{b['y']}:{b['w']}:{b['h']}:{b['digest']}".encode("utf-8")).digest()
            for b in blocks
        ]

        while len(level) > 1:
            if len(level) % 2 == 1:
                level.append(level[-1])
            next_level = []
            for i in range(0, len(level), 2):
                next_level.append(hashlib.sha256(b"\x01" + level[i] + level[i + 1]).digest())
            level = next_level

        return level[0].hex()

    @staticmethod
    def verify_tampering(current_image_bgr: np.ndarray, reference_blocks: list) -> dict:
        """
        Recomputes block hashes on the current image and compares against reference blocks.
        Generates comprehensive tamper localization map.
        """
        h, w = current_image_bgr.shape[:2]
        tamper_map = []
        tampered_count = 0
        total_blocks = len(reference_blocks)

        for ref in reference_blocks:
            rx, ry, rw, rh = ref["x"], ref["y"], ref["w"], ref["h"]
            expected_hash = ref["digest"]

            if ry + rh > h or rx + rw > w:
                actual_hash = "DIMENSION_MISMATCH"
                is_tampered = True
            else:
                curr_pixels = current_image_bgr[ry:ry + rh, rx:rx + rw]
                curr_bytes = np.ascontiguousarray(curr_pixels).tobytes()
                actual_hash = hashlib.sha256(curr_bytes).hexdigest()
                is_tampered = (actual_hash != expected_hash)

            if is_tampered:
                tampered_count += 1

            tamper_map.append({
                "x": rx,
                "y": ry,
                "w": rw,
                "h": rh,
                "is_tampered": is_tampered,
                "expected_hash": expected_hash,
                "actual_hash": actual_hash
            })

        tamper_pct = round((tampered_count / max(1, total_blocks)) * 100.0, 2)

        return {
            "total_blocks": total_blocks,
            "tampered_block_count": tampered_count,
            "tamper_percentage": tamper_pct,
            "is_integrity_valid": (tampered_count == 0),
            "tamper_map": tamper_map
        }

    @staticmethod
    def simulate_image_tamper(image_bgr: np.ndarray, target_x: int, target_y: int, size: int = 40) -> np.ndarray:
        """
        Injects a physical pixel perturbation (simulated forgery/tampering) into the image.
        Replaces a localized block with synthetic noise and an alert stripe.
        """
        tampered_img = image_bgr.copy()
        h, w = tampered_img.shape[:2]

        x1 = max(0, min(target_x, w - size))
        y1 = max(0, min(target_y, h - size))
        x2 = min(w, x1 + size)
        y2 = min(h, y1 + size)

        # Generate distinct high-frequency noise perturbation
        noise = np.random.randint(0, 255, (y2 - y1, x2 - x1, 3), dtype=np.uint8)
        tampered_img[y1:y2, x1:x2] = noise

        # Draw a faint border to visually delineate the tampered patch
        cv2.rectangle(tampered_img, (x1, y1), (x2, y2), (0, 0, 220), 2)
        return tampered_img

tamper_service = TamperService()
