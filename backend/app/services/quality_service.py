import cv2
import numpy as np
from backend.app.services.rule_engine import rule_engine

class QualityService:
    @staticmethod
    def analyze_quality(image_bgr: np.ndarray) -> dict:
        """
        Analyzes the physical quality of the document image using thresholds
        configured in ocr_rules.yaml.
        """
        thresholds = rule_engine.ocr_rules.get("thresholds", {})
        blur_threshold = float(thresholds.get("blur_variance_threshold", 80.0))
        glare_threshold = float(thresholds.get("glare_saturation_threshold_pct", 12.0))
        min_width = int(thresholds.get("min_acceptable_resolution_width", 300))
        min_height = int(thresholds.get("min_acceptable_resolution_height", 200))

        height, width = image_bgr.shape[:2]
        megapixels = round((width * height) / 1_000_000.0, 3)

        # Convert to grayscale
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

        # 1. Blur estimation via Laplacian variance
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        is_blurry = lap_var < blur_threshold

        # 2. Brightness & Contrast
        brightness = float(np.mean(gray))
        contrast = float(np.std(gray))

        # 3. Glare estimation: percentage of pixels with intensity >= 250
        glare_pixels = np.sum(gray >= 250)
        glare_pct = round(float((glare_pixels / (width * height)) * 100.0), 2)
        is_glare_excessive = glare_pct > glare_threshold

        # 4. Resolution check
        is_low_res = width < min_width or height < min_height

        return {
            "width": width,
            "height": height,
            "megapixels": megapixels,
            "blur_score": round(lap_var, 2),
            "is_blurry": is_blurry,
            "brightness": round(brightness, 2),
            "contrast": round(contrast, 2),
            "glare_pct": glare_pct,
            "is_glare_excessive": is_glare_excessive,
            "is_low_res": is_low_res
        }

quality_service = QualityService()
