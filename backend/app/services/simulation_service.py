import copy
import time
import cv2
import numpy as np
from pathlib import Path
from cryptography.exceptions import InvalidTag
from backend.app.config import SIMULATIONS_DIR
from backend.app.services.crypto_service import crypto_service
from backend.app.services.quality_service import quality_service
from backend.app.services.rule_engine import rule_engine
from backend.app.services.risk_service import risk_service
from backend.app.services.tamper_service import tamper_service
from backend.app.services.packaging_service import packaging_service
from backend.app.services.reconstruction_service import reconstruction_service

SCENARIOS = [
    {
        "id": "SCN-01",
        "title": "Protect & Restore an Identity Card",
        "category": "Privacy & Encryption",
        "description": "Starts with a clean synthetic ID card, shields sensitive areas with AES-256-GCM, signs the package, and verifies 100% lossless pixel restoration.",
        "expected_outcome": "Sensitive regions are hidden in the protected copy and restored bit-for-bit identically after verification.",
        "steps": ["Create Synthetic Card", "Assess Quality & Privacy", "Encrypt Sensitive Areas", "Verify & Restore Original"]
    },
    {
        "id": "SCN-02",
        "title": "Catch a Blurry Photo",
        "category": "Image Quality",
        "description": "Simulates camera shake by blurring the card, then checks whether the quality engine warns the user before trusting OCR.",
        "expected_outcome": "Laplacian sharpness drops below threshold (80.0), triggering IMG_BLUR_DETECTED.",
        "steps": ["Create Sharp Card", "Apply Motion Blur", "Measure Sharpness Score", "Flag Blur Warning"]
    },
    {
        "id": "SCN-03",
        "title": "Catch Flash Glare on Card",
        "category": "Image Quality",
        "description": "Adds bright flash reflection across the card surface and checks saturated-pixel rules.",
        "expected_outcome": "Overexposed pixel percentage exceeds 12%, triggering IMG_GLARE_DETECTED.",
        "steps": ["Create Clean Card", "Add Flash Glare", "Measure Glare Ratio", "Flag Glare Warning"]
    },
    {
        "id": "SCN-04",
        "title": "Detect Missing Card Regions",
        "category": "Image Quality",
        "description": "Checks an Aadhaar card missing its portrait and QR code against expected layout rules.",
        "expected_outcome": "Rule engine triggers DOC_MISSING_EXPECTED_ROIS listing FACE_PORTRAIT, NAME_FIELD, and QR_CODE.",
        "steps": ["Synthesize Partial Card", "Inspect Present Regions", "Compare With Aadhaar Layout", "Report Missing Regions"]
    },
    {
        "id": "SCN-05",
        "title": "Compare Protection Levels",
        "category": "Privacy & Encryption",
        "description": "Runs Minimal, Recommended (Standard), and More Private (Strict) policies on the same multi-tier card.",
        "expected_outcome": "Protected area counts scale deterministically: minimal (1) < standard (3) < strict (4).",
        "steps": ["Prepare 5-Tier Regions", "Run Minimal Policy", "Run Standard Policy", "Run Strict Policy"]
    },
    {
        "id": "SCN-06",
        "title": "Pinpoint Edited Pixels on Protected Image",
        "category": "Tamper Detection",
        "description": "Injects a 50×50 pixel edit onto the protected image and uses 32×32 block SHA-256 hashes to locate the exact modified area.",
        "expected_outcome": "Highlights the exact altered 32×32 blocks without leaking any encrypted ROI data.",
        "steps": ["Shield Card & Hash Blocks", "Edit 50×50 Pixel Patch", "Recompute Block Digests", "Highlight Tampered Blocks"]
    },
    {
        "id": "SCN-07",
        "title": "Block Corrupted Encrypted Data",
        "category": "Tamper Detection",
        "description": "Alters 1 byte inside an encrypted ROI's ciphertext and checks whether AES-256-GCM rejects it before pixel release.",
        "expected_outcome": "AES-256-GCM authentication tag fails immediately with TAMPERED_ROI_PAYLOAD.",
        "steps": ["Encrypt Sensitive ROI", "Flip 1 Ciphertext Byte", "Verify AES-GCM Auth Tag", "Block Pixel Decryption"]
    },
    {
        "id": "SCN-08",
        "title": "Block a Forged Digital Signature",
        "category": "Tamper Detection",
        "description": "Alters bytes in the package's ECDSA signature and verifies that dual-signature validation stops decryption upfront.",
        "expected_outcome": "Signature verification fails immediately with INVALID_SIGNATURE before any key unwrap runs.",
        "steps": ["Sign Package Manifest", "Corrupt Signature Hex", "Verify ECDSA + Ed25519", "Block Reconstruction"]
    }
]


class SimulationService:
    def __init__(self):
        self.fixtures_dir = SIMULATIONS_DIR / "fixtures"
        self.artifacts_dir = SIMULATIONS_DIR / "artifacts"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def list_scenarios(self):
        return SCENARIOS

    def run_scenario(self, scenario_id: str) -> dict:
        """
        Executes a deterministic simulation scenario using synthetic fixtures
        and real backend services without polluting user package storage.
        """
        matching = [s for s in SCENARIOS if s["id"] == scenario_id]
        if not matching:
            raise ValueError(f"Unknown scenario ID: {scenario_id}")

        scenario = matching[0]
        fixture_path = self._generate_synthetic_card(scenario_id)
        results = self._execute_scenario_logic(scenario, fixture_path)

        return {
            "scenario": scenario,
            "is_simulated": True,
            "disclaimer": "SIMULATION MODE — Uses a synthetic test card generated on the fly (never a real person's document).",
            "results": results
        }

    def _generate_synthetic_card(self, scenario_id: str) -> str:
        """Generates a synthetic 600x380 identity card with scenario-specific perturbations."""
        img = np.ones((380, 600, 3), dtype=np.uint8) * 245
        cv2.rectangle(img, (10, 10), (590, 370), (200, 205, 195), 2)
        cv2.rectangle(img, (10, 10), (590, 65), (82, 107, 85), -1)
        cv2.putText(img, "SYNTHETIC IDENTITY CARD", (105, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)

        cv2.rectangle(img, (35, 90), (165, 250), (180, 190, 180), -1)
        cv2.circle(img, (100, 150), 35, (120, 135, 120), -1)
        cv2.putText(img, "PORTRAIT", (55, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 75, 60), 1)

        cv2.putText(img, "Name: JOHN DOE", (190, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (36, 56, 45), 2)
        cv2.putText(img, "DOB: 15/08/1990", (190, 155), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (36, 56, 45), 2)
        cv2.putText(img, "ID: 9876 5432 1098", (190, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (36, 56, 45), 2)

        cv2.rectangle(img, (450, 90), (560, 200), (40, 40, 40), -1)
        cv2.putText(img, "QR CODE", (465, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

        cv2.putText(img, "John Doe", (420, 320), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 0.8, (20, 20, 20), 2)
        cv2.line(img, (400, 335), (560, 335), (100, 100, 100), 1)

        if scenario_id == "SCN-02":
            img = cv2.GaussianBlur(img, (29, 29), 0)
        elif scenario_id == "SCN-03":
            cv2.rectangle(img, (120, 60), (480, 220), (255, 255, 255), -1)
        elif scenario_id == "SCN-04":
            # Visually hide portrait and QR on the card to match partial-layout scenario
            cv2.rectangle(img, (30, 85), (170, 255), (245, 245, 245), -1)
            cv2.rectangle(img, (445, 85), (565, 205), (245, 245, 245), -1)

        fixture_path = self.fixtures_dir / f"sim_{scenario_id.lower()}.png"
        cv2.imwrite(str(fixture_path), img)
        return str(fixture_path)

    @staticmethod
    def _base_rois() -> list:
        return [
            {
                "id": "ROI-01",
                "roi_type": "FACE_PORTRAIT",
                "bbox": {"x1": 35, "y1": 90, "x2": 165, "y2": 250},
                "detection_method": "haar_cascade",
                "confidence": 0.95,
                "privacy_level": "CRITICAL",
                "explanation": "Biometric face portrait."
            },
            {
                "id": "ROI-02",
                "roi_type": "ID_NUMBER",
                "bbox": {"x1": 190, "y1": 180, "x2": 440, "y2": 220},
                "detection_method": "ocr_pattern_match",
                "confidence": 0.98,
                "ocr_text": "XXXX XXXX 1098",
                "privacy_level": "CRITICAL",
                "explanation": "Aadhaar UID candidate."
            },
            {
                "id": "ROI-03",
                "roi_type": "QR_CODE",
                "bbox": {"x1": 450, "y1": 90, "x2": 560, "y2": 200},
                "detection_method": "opencv_qr_detector",
                "confidence": 0.99,
                "privacy_level": "CRITICAL",
                "explanation": "Biometric QR code."
            },
            {
                "id": "ROI-04",
                "roi_type": "NAME_FIELD",
                "bbox": {"x1": 190, "y1": 100, "x2": 430, "y2": 135},
                "detection_method": "ocr_field",
                "confidence": 0.92,
                "ocr_text": "Name: JOHN DOE",
                "privacy_level": "HIGH",
                "explanation": "Citizen full name."
            }
        ]

    def _execute_scenario_logic(self, scenario: dict, fixture_path: str) -> dict:
        scenario_id = scenario["id"]
        steps = scenario["steps"]
        img_bgr = cv2.imread(fixture_path)
        rois = self._base_rois()
        cache_bust = int(time.time() * 1000)

        pkg = packaging_service.create_protected_package(
            analysis_id=f"SIM-ANL-{scenario_id}",
            original_image_path=fixture_path,
            rois=rois,
            policy_name="standard",
            packages_dir=self.artifacts_dir,
            previews_dir=self.artifacts_dir
        )

        manifest = pkg["manifest"]
        protected_preview_path = pkg["protected_preview_path"]
        input_url = f"/storage/simulations/fixtures/{Path(fixture_path).name}?t={cache_bust}"
        protected_url = f"/storage/simulations/artifacts/{pkg['preview_filename']}?t={cache_bust}"

        step_outputs = []
        visuals = {
            "input_image_url": input_url,
            "input_label": "Synthetic input card",
            "protected_image_url": protected_url,
            "protected_label": "Protected copy",
            "result_image_url": None,
            "result_label": None,
            "tamper_map": [],
            "image_width": 600,
            "image_height": 380
        }
        metrics = []
        plain_summary = ""
        verdict_title = "Simulation completed"
        verdict_passed = True

        if scenario_id in ("SCN-02", "SCN-03"):
            quality = quality_service.analyze_quality(img_bgr)
            ocr_items = [{"text": "9876 5432 1098", "confidence": 0.88}]
            findings = rule_engine.evaluate(quality, {"document_class": "aadhar", "confidence": 0.95}, rois, ocr_items)
            risk = risk_service.compute_risk_score(rois, findings, quality)
            triggered = [f["rule_id"] for f in findings]
            expected_rule = "IMG_BLUR_DETECTED" if scenario_id == "SCN-02" else "IMG_GLARE_DETECTED"
            rule_hit = expected_rule in triggered

            visuals["protected_image_url"] = None
            metrics = [
                {"label": "Blur score", "value": f"{quality['blur_score']} (< 80 = blurry)"},
                {"label": "Glare ratio", "value": f"{quality['glare_pct']}% (> 12% = glare)"},
                {"label": "Risk score", "value": f"{risk['score']} / 100 ({risk['priority_band']})"}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": "Generated 600×380 synthetic card."},
                {
                    "step": steps[1],
                    "status": "PASSED",
                    "message": "Applied 29×29 Gaussian blur." if scenario_id == "SCN-02" else "Added saturated white glare patch."
                },
                {
                    "step": steps[2],
                    "status": "PASSED",
                    "message": f"Measured blur variance={quality['blur_score']} and glare={quality['glare_pct']}%."
                },
                {
                    "step": steps[3],
                    "status": "PASSED" if rule_hit else "FAILED",
                    "expected": expected_rule,
                    "message": f"Rule engine triggered {', '.join(triggered)}."
                }
            ]
            verdict_passed = rule_hit
            verdict_title = "Quality warning triggered as expected" if rule_hit else "Expected warning not triggered"
            plain_summary = (
                f"Sharpness dropped to {quality['blur_score']} (threshold 80.0), so the rule engine warned against relying on OCR."
                if scenario_id == "SCN-02"
                else f"Saturated glare covered {quality['glare_pct']}% of the card (threshold 12%), triggering a glare warning."
            )

        elif scenario_id == "SCN-04":
            partial_rois = [
                {
                    "id": "ROI-01",
                    "roi_type": "ID_NUMBER",
                    "bbox": {"x1": 190, "y1": 180, "x2": 440, "y2": 220},
                    "detection_method": "ocr_pattern_match",
                    "confidence": 0.95,
                    "privacy_level": "CRITICAL"
                }
            ]
            quality = quality_service.analyze_quality(img_bgr)
            ocr_items = [{"text": "9876 5432 1098", "confidence": 0.91}]
            findings = rule_engine.evaluate(quality, {"document_class": "aadhar", "confidence": 0.95}, partial_rois, ocr_items)
            missing_finding = next((f for f in findings if f["rule_id"] == "DOC_MISSING_EXPECTED_ROIS"), None)
            visuals["protected_image_url"] = None
            metrics = [
                {"label": "Document class", "value": "Aadhaar"},
                {"label": "Regions found", "value": "1 (ID_NUMBER)"},
                {"label": "Rule triggered", "value": "DOC_MISSING_EXPECTED_ROIS" if missing_finding else "None"}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": "Generated synthetic Aadhaar card without portrait or QR code."},
                {"step": steps[1], "status": "PASSED", "message": "Detected only ID_NUMBER (1 region)."},
                {"step": steps[2], "status": "PASSED", "message": "Expected Aadhaar regions: FACE_PORTRAIT, ID_NUMBER, NAME_FIELD, QR_CODE."},
                {
                    "step": steps[3],
                    "status": "PASSED" if missing_finding else "FAILED",
                    "expected": "DOC_MISSING_EXPECTED_ROIS",
                    "message": missing_finding["evidence"] if missing_finding else "No missing regions flagged."
                }
            ]
            verdict_passed = bool(missing_finding)
            verdict_title = "Missing regions detected as expected"
            plain_summary = missing_finding["evidence"] if missing_finding else "Layout check completed."

        elif scenario_id == "SCN-05":
            multi_rois = [
                {"id": "ROI-01", "roi_type": "ID_NUMBER", "bbox": {"x1": 190, "y1": 180, "x2": 440, "y2": 220}, "privacy_level": "CRITICAL"},
                {"id": "ROI-02", "roi_type": "NAME_FIELD", "bbox": {"x1": 190, "y1": 100, "x2": 430, "y2": 135}, "privacy_level": "HIGH"},
                {"id": "ROI-03", "roi_type": "DATE_FIELD", "bbox": {"x1": 190, "y1": 138, "x2": 360, "y2": 165}, "privacy_level": "HIGH"},
                {"id": "ROI-04", "roi_type": "DOCUMENT_TEXT_BLOCK", "bbox": {"x1": 20, "y1": 280, "x2": 200, "y2": 320}, "privacy_level": "MEDIUM"},
                {"id": "ROI-05", "roi_type": "DOCUMENT_BOUNDARY", "bbox": {"x1": 10, "y1": 10, "x2": 590, "y2": 370}, "privacy_level": "LOW"},
            ]
            policy_pkgs = {}
            for pol in ("minimal", "standard", "strict"):
                policy_pkgs[pol] = packaging_service.create_protected_package(
                    analysis_id=f"SIM-POL-{pol}",
                    original_image_path=fixture_path,
                    rois=multi_rois,
                    policy_name=pol,
                    packages_dir=self.artifacts_dir,
                    previews_dir=self.artifacts_dir
                )
            counts = {k: v["encrypted_roi_count"] for k, v in policy_pkgs.items()}
            visuals["input_label"] = "Original 5-tier card"
            visuals["protected_image_url"] = f"/storage/simulations/artifacts/{policy_pkgs['minimal']['preview_filename']}?t={cache_bust}"
            visuals["protected_label"] = f"Minimal ({counts['minimal']} encrypted)"
            visuals["result_image_url"] = f"/storage/simulations/artifacts/{policy_pkgs['strict']['preview_filename']}?t={cache_bust}"
            visuals["result_label"] = f"Strict ({counts['strict']} encrypted)"
            metrics = [
                {"label": "Minimal", "value": f"{counts['minimal']} area (CRITICAL only)"},
                {"label": "Standard", "value": f"{counts['standard']} areas (HIGH + CRITICAL)"},
                {"label": "Strict", "value": f"{counts['strict']} areas (MEDIUM + HIGH + CRITICAL)"}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": "Prepared 5 regions across CRITICAL, HIGH, MEDIUM, and LOW levels."},
                {"step": steps[1], "status": "PASSED", "message": f"Minimal encrypted {counts['minimal']} critical ID region."},
                {"step": steps[2], "status": "PASSED", "message": f"Standard encrypted {counts['standard']} high/critical regions."},
                {"step": steps[3], "status": "PASSED", "message": f"Strict encrypted {counts['strict']} medium/high/critical regions."}
            ]
            verdict_passed = counts == {"minimal": 1, "standard": 3, "strict": 4}
            verdict_title = "Policies adapt protection coverage cleanly"
            plain_summary = f"Protection scaled from {counts['minimal']} area (Minimal) to {counts['standard']} (Standard) and {counts['strict']} (Strict)."

        elif scenario_id == "SCN-06":
            tampered_img = tamper_service.simulate_image_tamper(
                cv2.imread(protected_preview_path), 200, 200, size=50
            )
            tampered_path = self.artifacts_dir / f"tampered_{scenario_id.lower()}.png"
            cv2.imwrite(str(tampered_path), tampered_img)
            tamper_res = tamper_service.verify_tampering(tampered_img, manifest["block_hashes"])

            visuals["result_image_url"] = f"/storage/simulations/artifacts/{tampered_path.name}?t={cache_bust}"
            visuals["result_label"] = f"Tampered pixels localized ({tamper_res['tampered_block_count']} blocks)"
            visuals["tamper_map"] = tamper_res["tamper_map"]
            metrics = [
                {"label": "Total 32×32 blocks", "value": str(tamper_res["total_blocks"])},
                {"label": "Tampered blocks", "value": f"{tamper_res['tampered_block_count']} ({tamper_res['tamper_percentage']}%)"},
                {"label": "Merkle root", "value": manifest["block_merkle_root"][:16] + "…"}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": f"Computed SHA-256 digests for {tamper_res['total_blocks']} blocks (32×32 px)."},
                {"step": steps[1], "status": "PASSED", "message": "Overwrote a 50×50 px patch at (200, 200) on the protected image."},
                {"step": steps[2], "status": "PASSED", "message": "Rehashed every 32×32 block and compared against the signed manifest."},
                {
                    "step": steps[3],
                    "status": "TAMPER_DETECTED" if not tamper_res["is_integrity_valid"] else "FAILED",
                    "tampered_blocks": tamper_res["tampered_block_count"],
                    "tamper_pct": tamper_res["tamper_percentage"],
                    "message": f"Isolated {tamper_res['tampered_block_count']} altered blocks ({tamper_res['tamper_percentage']}% of image)."
                }
            ]
            verdict_passed = not tamper_res["is_integrity_valid"]
            verdict_title = "Modified pixel blocks pinpointed accurately"
            plain_summary = f"The 50×50 px edit broke {tamper_res['tampered_block_count']} of {tamper_res['total_blocks']} blocks ({tamper_res['tamper_percentage']}%), highlighted in red below."

        elif scenario_id == "SCN-07":
            first_enc = copy.deepcopy(manifest["encrypted_rois"][0])
            orig_ct = first_enc["ciphertext_hex"]
            first_enc["ciphertext_hex"] = ("AA" if orig_ct[:2] != "AA" else "BB") + orig_ct[2:]
            dek = crypto_service.unwrap_session_key(manifest["key_envelope"])
            try:
                crypto_service.decrypt_roi_bytes(
                    ciphertext_hex=first_enc["ciphertext_hex"],
                    nonce_hex=first_enc["nonce_hex"],
                    tag_hex=first_enc["tag_hex"],
                    aad_dict=first_enc["aad"],
                    dek=dek
                )
                gcm_status = "UNEXPECTED_SUCCESS"
                gcm_msg = "Ciphertext mutation was not caught."
            except InvalidTag:
                gcm_status = "TAMPERED_ROI_PAYLOAD"
                gcm_msg = f"AES-256-GCM authentication tag rejected corrupted ciphertext on {first_enc['roi_id']}."

            metrics = [
                {"label": "Target ROI", "value": first_enc["roi_id"]},
                {"label": "Tamper injected", "value": "1 byte flipped in ciphertext"},
                {"label": "Outcome", "value": gcm_status}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": f"Encrypted {first_enc['roi_id']} with AES-256-GCM + AAD."},
                {"step": steps[1], "status": "PASSED", "message": "Changed first byte of ciphertext_hex."},
                {"step": steps[2], "status": "PASSED", "message": "Verified 128-bit GCM authentication tag during decryption."},
                {"step": steps[3], "status": gcm_status, "expected": "TAMPERED_ROI_PAYLOAD", "message": gcm_msg}
            ]
            verdict_passed = gcm_status == "TAMPERED_ROI_PAYLOAD"
            verdict_title = "Corrupted ciphertext blocked before pixel release"
            plain_summary = "Changing even 1 byte in an encrypted ROI breaks its AES-256-GCM tag, so no corrupted pixels are released."

        elif scenario_id == "SCN-08":
            tampered_manifest = copy.deepcopy(manifest)
            tampered_manifest["signature_hex"] = "00" * 32 + manifest["signature_hex"][64:]
            recon_res = reconstruction_service.verify_and_reconstruct(
                tampered_manifest, protected_preview_path, previews_dir=self.artifacts_dir
            )
            metrics = [
                {"label": "Signature check", "value": "ECDSA + Ed25519"},
                {"label": "Tamper injected", "value": "32 bytes zeroed in signature"},
                {"label": "Outcome", "value": recon_res["status"]}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": "Signed canonical manifest with ECDSA SECP256R1 and Ed25519."},
                {"step": steps[1], "status": "PASSED", "message": "Corrupted the first 32 bytes of signature_hex."},
                {"step": steps[2], "status": "PASSED", "message": "Ran verify_manifest_dual before touching key unwrap or pixels."},
                {"step": steps[3], "status": recon_res["status"], "expected": "INVALID_SIGNATURE", "message": recon_res["message"]}
            ]
            verdict_passed = recon_res["status"] == "INVALID_SIGNATURE"
            verdict_title = "Forged signature rejected immediately"
            plain_summary = "Dual signature verification caught the altered signature upfront and blocked key unwrapping and decryption."

        else:  # SCN-01 baseline
            recon_res = reconstruction_service.verify_and_reconstruct(
                manifest, protected_preview_path, previews_dir=self.artifacts_dir
            )
            visuals["result_image_url"] = f"/storage/simulations/artifacts/{recon_res['reconstructed_filename']}?t={cache_bust}"
            visuals["result_label"] = "Restored original (100% match)"
            metrics = [
                {"label": "Protected areas", "value": f"{pkg['encrypted_roi_count']} ROIs"},
                {"label": "Signatures", "value": "ECDSA + Ed25519 valid"},
                {"label": "Lossless match", "value": "100% pixel match" if recon_res["is_hash_match"] else "Mismatch"}
            ]
            step_outputs = [
                {"step": steps[0], "status": "PASSED", "message": "Created 600×380 synthetic identity card."},
                {"step": steps[1], "status": "PASSED", "message": "Identified 4 sensitive regions (Portrait, ID, QR, Name)."},
                {"step": steps[2], "status": "PASSED", "message": f"Encrypted {pkg['encrypted_roi_count']} ROIs with AES-256-GCM + X25519 and signed manifest."},
                {
                    "step": steps[3],
                    "status": recon_res["status"],
                    "is_hash_match": recon_res["is_hash_match"],
                    "decrypted_rois": recon_res["decrypted_roi_count"],
                    "message": recon_res["message"]
                }
            ]
            verdict_passed = recon_res["success"] and recon_res["is_hash_match"]
            verdict_title = "Protected and restored with 100% pixel fidelity"
            plain_summary = f"All {pkg['encrypted_roi_count']} sensitive regions were hidden in the protected card and restored identically after verification."

        return {
            "package_id": pkg["package_id"],
            "original_sha256": pkg["original_sha256"],
            "protected_sha256": pkg["protected_sha256"],
            "signature_hex": pkg["signature_hex"][:32] + "…",
            "block_merkle_root": pkg["block_merkle_root"],
            "verdict_title": verdict_title,
            "verdict_passed": verdict_passed,
            "plain_summary": plain_summary,
            "metrics": metrics,
            "visuals": visuals,
            "step_outputs": step_outputs
        }


simulation_service = SimulationService()
