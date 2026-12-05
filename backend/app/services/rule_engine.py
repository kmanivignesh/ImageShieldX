import yaml
from pathlib import Path
from backend.app.config import RULES_DIR

class RuleEngine:
    def __init__(self):
        self.rules_dir = Path(RULES_DIR)
        self.ocr_rules = self._load_yaml("ocr_rules.yaml")
        self.region_rules = self._load_yaml("region_rules.yaml")
        self.privacy_rules = self._load_yaml("privacy_rules.yaml")
        self.risk_rules = self._load_yaml("risk_rules.yaml")
        self.action_policies = self._load_yaml("action_policies.yaml")

    def _load_yaml(self, filename: str) -> dict:
        file_path = self.rules_dir / filename
        if not file_path.exists():
            print(f"[RuleEngine] WARNING: Rule file {filename} does not exist at {file_path}")
            return {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"[RuleEngine] Error loading {filename}: {e}")
            return {}

    def evaluate(self, quality: dict, doc_detection: dict, rois: list, ocr_items: list) -> list:
        """
        Evaluates declarative rules against input data and returns a list of RuleFinding dicts.
        """
        findings = []

        # 1. Quality-based rules
        if quality.get("is_blurry", False):
            findings.append({
                "rule_id": "IMG_BLUR_DETECTED",
                "rule_name": "Image Blur Detected",
                "severity": "MEDIUM",
                "evidence": f"Laplacian variance = {quality.get('blur_score')}",
                "explanation": "Image sharpness is lower than acceptable threshold, potentially degrading OCR precision.",
                "recommended_action": "Rescan or capture document with steady illumination and sharp camera focus."
            })

        if quality.get("is_glare_excessive", False):
            findings.append({
                "rule_id": "IMG_GLARE_DETECTED",
                "rule_name": "Excessive Glare Detected",
                "evidence": f"Saturated pixel ratio = {quality.get('glare_pct')}%",
                "explanation": "High specular reflection observed on card surface.",
                "recommended_action": "Reposition card away from direct overhead flash or intense specular light."
            })

        if quality.get("is_low_res", False):
            thresholds = self.ocr_rules.get("thresholds", {})
            min_w = thresholds.get("min_acceptable_resolution_width", 300)
            min_h = thresholds.get("min_acceptable_resolution_height", 200)
            findings.append({
                "rule_id": "IMG_LOW_RESOLUTION",
                "rule_name": "Low Image Resolution",
                "severity": "HIGH",
                "evidence": f"Dimensions: {quality.get('width')}x{quality.get('height')}",
                "explanation": f"Image dimensions are below recommended {min_w}x{min_h} minimum threshold.",
                "recommended_action": "Capture document with higher optical resolution."
            })

        # 2. OCR-based rules
        if not ocr_items:
            findings.append({
                "rule_id": "OCR_EMPTY_OUTPUT",
                "rule_name": "Empty OCR Output",
                "severity": "HIGH",
                "evidence": "No alphanumeric strings detected",
                "explanation": "Optical character recognition returned zero text items.",
                "recommended_action": "Check document orientation, invert contrast, or verify card face is visible."
            })
        else:
            min_ocr_conf = float(self.ocr_rules.get("thresholds", {}).get("min_ocr_confidence", 0.40))
            low_conf_count = sum(1 for item in ocr_items if item.get("confidence", 1.0) < min_ocr_conf)
            if low_conf_count > 0:
                findings.append({
                    "rule_id": "OCR_CONF_LOW",
                    "rule_name": "Low OCR Text Confidence",
                    "severity": "MEDIUM",
                    "evidence": f"{low_conf_count} text elements with confidence < {min_ocr_conf:.2f}",
                    "explanation": "Certain characters or fields may have subtle misreadings.",
                    "recommended_action": "Human review advised before relying on OCR text content."
                })

        # 3. Document structural rules
        doc_class = doc_detection.get("document_class", "unknown") if doc_detection else "unknown"
        layout_rules = self.region_rules.get("document_layout_expectations", {})
        if doc_class in layout_rules:
            expected = layout_rules[doc_class].get("expected_regions", [])
            detected_types = {r["roi_type"] for r in rois}
            missing = [exp for exp in expected if exp not in detected_types]
            if missing:
                findings.append({
                    "rule_id": "DOC_MISSING_EXPECTED_ROIS",
                    "rule_name": f"Missing Expected {doc_class.upper()} ROIs",
                    "severity": "MEDIUM",
                    "evidence": f"Missing region categories: {', '.join(missing)}",
                    "explanation": f"Card layout expects {', '.join(expected)}, but {', '.join(missing)} were not clearly localized.",
                    "recommended_action": "Inspect document edges for physical cropping or severe occlusion."
                })

        # 4. Sensitive privacy fields requiring protection
        critical_rois = [r for r in rois if r.get("privacy_level") == "CRITICAL"]
        if critical_rois:
            findings.append({
                "rule_id": "PRIVACY_CRITICAL_EXPOSURE",
                "rule_name": "Critical Privacy ROIs Identified",
                "severity": "HIGH",
                "evidence": f"{len(critical_rois)} critical biometric/ID regions detected: {', '.join(r['roi_type'] for r in critical_rois)}",
                "explanation": "Unencrypted government identification numbers and biometrics violate privacy regulations.",
                "recommended_action": "Apply adaptive AES-256-GCM ROI selective encryption."
            })

        return findings

rule_engine = RuleEngine()
