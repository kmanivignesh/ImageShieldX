from backend.app.services.rule_engine import rule_engine

class RiskService:
    def __init__(self):
        self.risk_rules = rule_engine.risk_rules
        self.action_policies = rule_engine.action_policies

    def compute_risk_score(self, rois: list, findings: list, quality: dict, verification_status: str = None) -> dict:
        """
        Computes an explainable privacy-risk score on 0-100 scale:
        - Sensitivity of exposed regions
        - OCR uncertainty
        - Image quality degradation
        - Missing expected regions
        - Integrity / tamper status
        """
        weights = self.risk_rules.get("weights", {})
        score = 0.0
        explanations = []

        # 1. Unprotected sensitive regions
        crit_unprot = sum(1 for r in rois if r.get("privacy_level") == "CRITICAL" and not r.get("is_encrypted", False))
        if crit_unprot > 0:
            val = min(40.0, crit_unprot * weights.get("unprotected_critical_roi", 25.0))
            score += val
            explanations.append(f"{crit_unprot} unprotected CRITICAL region(s) exposed (+{val:.1f})")

        high_unprot = sum(1 for r in rois if r.get("privacy_level") == "HIGH" and not r.get("is_encrypted", False))
        if high_unprot > 0:
            val = min(25.0, high_unprot * weights.get("unprotected_high_roi", 15.0))
            score += val
            explanations.append(f"{high_unprot} unprotected HIGH region(s) exposed (+{val:.1f})")

        # 2. Identified sensitive types presence (baseline potential exposure)
        types_present = {r.get("roi_type") for r in rois}
        if "ID_NUMBER" in types_present:
            score += weights.get("id_number_detected", 18.0)
            explanations.append("Government identification number present")
        if "FACE_PORTRAIT" in types_present:
            score += weights.get("face_detected", 15.0)
            explanations.append("Biometric portrait face identified")
        if "SIGNATURE" in types_present:
            score += weights.get("signature_detected", 12.0)
            explanations.append("Citizen signature cluster identified")
        if "QR_CODE" in types_present:
            score += weights.get("qr_detected", 12.0)
            explanations.append("Encoded biometric QR code identified")
        if "NAME_FIELD" in types_present:
            score += weights.get("name_detected", 8.0)
            explanations.append("Personal name field identified")

        # 3. Quality, OCR & Structural penalties
        if quality.get("is_blurry", False):
            val = weights.get("image_blur_penalty", 8.0)
            score += val
            explanations.append(f"Image blur degradation (+{val:.1f})")

        if quality.get("is_glare_excessive", False):
            val = weights.get("image_glare_penalty", 8.0)
            score += val
            explanations.append(f"Excessive surface glare (+{val:.1f})")

        finding_ids = {f.get("rule_id") for f in findings}
        if "OCR_CONF_LOW" in finding_ids or "OCR_EMPTY_OUTPUT" in finding_ids:
            val = weights.get("ocr_uncertainty_penalty", 10.0)
            score += val
            explanations.append(f"OCR extraction uncertainty (+{val:.1f})")

        if "DOC_MISSING_EXPECTED_ROIS" in finding_ids:
            val = weights.get("missing_expected_roi_penalty", 12.0)
            score += val
            explanations.append(f"Missing expected document region(s) (+{val:.1f})")

        # 4. Cryptographic integrity penalties
        if verification_status in ["TAMPERED", "INVALID_SIGNATURE", "TAMPERED_ROI_PAYLOAD"]:
            val = weights.get("signature_verification_failed", 50.0)
            score += val
            explanations.append(f"Cryptographic verification alert: {verification_status} (+{val:.1f})")

        # If all sensitive regions are encrypted, give substantial privacy protection reduction!
        if len(rois) > 0 and all(r.get("is_encrypted", False) for r in rois if r.get("privacy_level") in ["HIGH", "CRITICAL"]):
            score = max(5.0, score * 0.25)  # 75% risk mitigation through AES-256-GCM
            explanations.append("Mitigation: Active AES-256-GCM selective encryption applied (-75%)")

        score = min(100.0, max(0.0, round(score, 1)))

        # Determine band
        band = "LOW"
        bands = self.risk_rules.get("bands", [])
        for b in bands:
            if b["min"] <= score <= b["max"]:
                band = b["name"]
                break

        # Determine automated action policies
        policy_dict = self.action_policies.get("policies", {})
        band_actions = policy_dict.get(band, {}).get("actions", [])

        return {
            "score": score,
            "priority_band": band,
            "explanations": explanations,
            "actions": band_actions
        }

risk_service = RiskService()
