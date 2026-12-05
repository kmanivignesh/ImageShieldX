# Document 3 — System Architecture, REST API, Database & Rule Engine Reference

**Runtime Stack:** FastAPI (`>=0.100.0`) + Uvicorn + SQLAlchemy (`>=2.0.0`, SQLite) + React `19.3.1` + TypeScript `6.0.3` + Tailwind CSS `4.3.3` + Vite `8.3.4`  
**Core Entrypoints:** [`backend/app/main.py`](../backend/app/main.py), [`backend/app/config.py`](../backend/app/config.py), [`frontend/src/App.tsx`](../frontend/src/App.tsx)

---

## 1. Backend Application Topology ([main.py](../backend/app/main.py))

On boot, FastAPI executes:
1. `Base.metadata.create_all(bind=engine)` to create missing SQLite tables inside `storage/imageshieldx.db`.
2. `ensure_schema_migrations()` ([session.py](../backend/app/database/session.py)) to additively migrate `protected_packages.key_mode`, `audit_events.prev_event_hash`, and `audit_events.event_hash` without data loss.
3. Static directory mounts:
   - `/storage/uploads` → `UPLOADS_DIR` (`storage/uploads/`)
   - `/storage/previews` → `PREVIEWS_DIR` (`storage/previews/`)
   - `/storage/simulations` → `SIMULATIONS_DIR` (`storage/simulations/`)
   - `/sample_data` → `SAMPLE_DATA_DIR` (`sample_data/`, mounted if present)
   - `/assets` → `frontend/dist/assets/` (production React bundle)
4. Registers 6 API routers (`health`, `analysis`, `crypto`, `reconstruction`, `simulation`, `history`) + SPA fallback returning `frontend/dist/index.html`.
5. Configures `DEVICE = "cuda" if torch.cuda.is_available() else "cpu"` ([config.py](../backend/app/config.py)), `DEFAULT_BLOCK_SIZE = 32`, `DEFAULT_CONF_THRESHOLD = 0.25`, `DEFAULT_INFERENCE_SIZE = 640`.

---

## 2. Complete REST API & Schema Specification

### 2.1 Health & System Telemetry ([routes_health.py](../backend/app/api/routes_health.py))

| Endpoint | Response Fields | Purpose |
|---|---|---|
| `GET /api/health` | `{"status": "ok", "framework": "ImageShieldX"}` | Lightweight liveness probe |
| `GET /api/health/status` | `yolo_model_loaded`, `yolo_checkpoint_path`, `yolo_classes`, `device`, `cuda_available`, `easyocr_ready`, `key_pairs_ready`, `storage_healthy`, `active_analyses_count`, `packages_count`, `audit_chain` (`valid`, `checked_events`, `broken_id`), `keys` (X25519/ECDSA/Ed25519 PEMs + fingerprints) | Full readiness, active public keys, and live audit chain verification |

### 2.2 Ingestion, EXIF Scrubbing & ROI Editing ([routes_analysis.py](../backend/app/api/routes_analysis.py))

| Endpoint | Request | Key Processing & Output (`AnalysisResponse`) |
|---|---|---|
| `GET /api/analyze/samples` | — | Lists sample ID cards in `SAMPLE_DATA_DIR` (`filename`, `doc_type`, `path`) |
| `POST /api/analyze/sample/{sample_name}` | Path param `sample_name` | Copies sample to `UPLOADS_DIR` with `ANL-<8HEX>` and executes full CV/OCR/Rule/Risk pipeline |
| `POST /api/analyze/upload` | `multipart/form-data`: `file` (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.webp`) | Plain `def` threadpool handler; `_strip_exif_and_save` applies `ImageOps.exif_transpose` and strips EXIF/GPS metadata; runs full pipeline |
| `GET /api/analyze/{analysis_id}` | Path param | Reloads `AnalysisResponse` (`rois`, `findings`, recomputed `quality`, latest `package_id`, `recommended_actions`) |
| `PUT /api/analyze/{analysis_id}/rois` | JSON `UpdateRoisRequest` (`rois: List[RoiItem]`) | Replaces ROI rows on analysis, clamps bounding boxes to `[0..width, 0..height]`, recomputes `privacy_risk_score` / `priority_band`, logs `ROI_EDITED` |

### 2.3 Encryption & `.isxp` Packaging ([routes_crypto.py](../backend/app/api/routes_crypto.py))

- **`POST /api/crypto/encrypt`** (`EncryptRequest`):
  - Input: `{ analysis_id, policy: "standard"|"strict"|"minimal"|"all"|"custom", custom_roi_ids?: string[], block_size: 32, passphrase?: string, recipient_public_key_pem?: string }`
  - Executes `PackagingService.create_protected_package`, saves `<PKG>.isxp` & `preview_<PKG>.png`, updates `AnalysisRecord` (`status="ENCRYPTED"`), recalculates mitigated `privacy_risk_score` (`-75%` when all `HIGH`/`CRITICAL` ROIs are encrypted), logs `PACKAGE_ENCRYPTED`, returns `EncryptResponse`.
- **`GET /api/crypto/package/{package_id}`**: Returns parsed JSON manifest of stored `.isxp`.
- **`GET /api/crypto/download/{package_id}`**: Streams `<package_id>.isxp` as downloadable attachment.

### 2.4 Verification, Tamper Localization & Reconstruction ([routes_reconstruction.py](../backend/app/api/routes_reconstruction.py))

- **`POST /api/reconstruct`** (`DecryptReconstructRequest`):
  - Input: `{ package_id, recipient_private_key_pem?: string, passphrase?: string }`
  - Looks up local `ProtectedPackageRecord` + `preview_<PKG>.png` and runs `ReconstructionService.verify_and_reconstruct`.
- **`POST /api/reconstruct/upload`** (`multipart/form-data`):
  - Inputs: `package_file` (required `.isxp` JSON), `protected_image` (optional external PNG to verify against manifest's `block_hashes`), `recipient_private_key_pem` (optional Form string), `passphrase` (optional Form string).
  - Supports **zero-DB / cross-workspace portability** via embedded `protected_preview_b64` inside `.isxp` v2.0.0 manifests.
  - On failure, returns fail-closed status (`INVALID_SIGNATURE`, `INVALID_MERKLE_COMMITMENT`, `PASSPHRASE_REQUIRED`, `INVALID_PASSPHRASE`, `UNAUTHORIZED_KEY_ERROR`, `TAMPERED_PREVIEW_PAYLOAD`, `TAMPERED_ROI_PAYLOAD`, `DECRYPTION_FAILED`) and writes `ALERT` audit event `RECONSTRUCTION_BLOCKED`.

### 2.5 Simulation & History ([routes_simulation.py](../backend/app/api/routes_simulation.py), [routes_history.py](../backend/app/api/routes_history.py))

- `GET /api/simulation/scenarios`: Lists all **8** simulation scenarios (`SCN-01`–`SCN-08`).
- `POST /api/simulation/run/{scenario_id}`: Runs synthetic card simulation into isolated `storage/simulations/` and logs `SIMULATION_EXECUTED`.
- `GET /api/history/metrics`: Returns dashboard KPIs (`total_images`, `total_rois`, `sensitive_rois`, `encrypted_rois`, `total_verifications`, `verified_clean`, `tampered_count`, `reconstructed_count`, latest 6 `recent_events`).
- `GET /api/history/analyses?limit=50`: Returns chronologically sorted workspace records + latest associated `package_id`.
- `DELETE /api/history/analysis/{analysis_id}`: Deletes original, protected, reconstructed images, `.isxp` files on disk, cascade-deletes SQLite child records, and logs `RECORD_DELETED`.

---

## 3. SQLite Relational Schema ([models.py](../backend/app/database/models.py))

```mermaid
erDiagram
    ANALYSIS_RECORDS ||--o{ ROI_RECORDS : "contains"
    ANALYSIS_RECORDS ||--o{ RULE_FINDINGS : "triggers"
    ANALYSIS_RECORDS ||--o{ PROTECTED_PACKAGES : "seals"
    ANALYSIS_RECORDS {
        string id PK "ANL-xxxxxxxx"
        string filename
        string document_class
        float document_confidence
        float privacy_risk_score
        string priority_band
        string original_sha256
        string protected_sha256
        string reconstructed_sha256
        string status "ANALYZED|ENCRYPTED|RECONSTRUCTED"
    }
    ROI_RECORDS {
        string id PK "ANL-xxx-ROI-xx"
        string analysis_id FK
        string roi_type
        int bbox_x1
        int bbox_y1
        int bbox_x2
        int bbox_y2
        string privacy_level "LOW|MEDIUM|HIGH|CRITICAL"
        boolean is_encrypted
        string encryption_status "PLAINTEXT|ENCRYPTED|DECRYPTED"
    }
    RULE_FINDINGS {
        int id PK
        string analysis_id FK
        string rule_id
        string severity
        text evidence
    }
    PROTECTED_PACKAGES {
        string id PK "PKG-xxxxxxxxxxxx"
        string analysis_id FK
        string key_mode "x25519|passphrase"
        string public_key_id
        string ephemeral_public_key_hex
        text wrapped_key_hex
        text signature_hex
        int total_blocks
        int encrypted_roi_count
    }
    VERIFICATION_RECORDS {
        int id PK
        string package_id
        boolean is_signature_valid
        boolean is_integrity_valid
        int tampered_block_count
        float tamper_percentage
        text tamper_map_json
        string verification_status
    }
    AUDIT_EVENTS {
        int id PK
        string analysis_id
        string package_id
        string event_type
        string severity
        text description
        text details_json "Secrets redacted"
        string prev_event_hash "GENESIS -> chain"
        string event_hash "SHA-256"
    }
```

---

## 4. Declarative Rule Engine & Quantitative Risk Formula

Rules are externalized in `backend/app/rules/*.yaml` and loaded on startup by `RuleEngine`:

### 4.1 Rule Thresholds (`ocr_rules.yaml` & `region_rules.yaml`)
- **Quality Thresholds:** `blur_variance_threshold = 80.0`, `glare_saturation_threshold_pct = 12.0`, `min_acceptable_resolution_width = 300`, `min_acceptable_resolution_height = 200`, `min_ocr_confidence = 0.40`.
- **Expected Structural Layouts (`region_rules.yaml`):**
  - `aadhar`: `["FACE_PORTRAIT", "ID_NUMBER", "NAME_FIELD", "QR_CODE"]`
  - `pan`: `["FACE_PORTRAIT", "ID_NUMBER", "NAME_FIELD", "SIGNATURE"]`
  - `voter`: `["FACE_PORTRAIT", "ID_NUMBER", "NAME_FIELD"]`
  - `driver-license` & `passport`: `["FACE_PORTRAIT", "ID_NUMBER", "NAME_FIELD", "DATE_FIELD"]`

### 4.2 Explainable Privacy-Risk Scoring ([risk_service.py](../backend/app/services/risk_service.py) & `risk_rules.yaml`)

1. **Unprotected Exposure:** `+25.0 × count(unencrypted CRITICAL)` (capped at `40.0`) + `+15.0 × count(unencrypted HIGH)` (capped at `25.0`).
2. **Baseline PII Presence:** `+18.0` (`ID_NUMBER`) + `+15.0` (`FACE_PORTRAIT`) + `+12.0` (`SIGNATURE`) + `+12.0` (`QR_CODE`) + `+8.0` (`NAME_FIELD`).
3. **Quality / Structural / Integrity Penalties:** `+8.0` (blur), `+8.0` (glare), `+10.0` (`OCR_CONF_LOW` or `OCR_EMPTY_OUTPUT`), `+12.0` (`DOC_MISSING_EXPECTED_ROIS`), `+50.0` (cryptographic signature/payload failure).
4. **Encryption Mitigation:** If all `HIGH` and `CRITICAL` ROIs are encrypted (`is_encrypted == True`), total score is multiplied by **`0.25`** (`-75%` mitigation, floor `5.0`).
5. **Clamp `[0.0, 100.0]` & Map to Priority Band:** `LOW (0–19)`, `GUARDED (20–39)`, `MEDIUM (40–59)`, `HIGH (60–79)`, `CRITICAL (80–100)` → automated response actions from `action_policies.yaml`.

---

## 5. Automated Verification Suite & Local Runbook

### 5.1 Automated Tests (`Project/backend/tests/`)

| Test File | Test Cases (`18/18` core tests pass) | Verified Invariants |
|---|---|---|
| `test_crypto.py` | `test_aes_gcm_roundtrip`, `test_aes_gcm_tamper_detection`, `test_session_key_wrapping_x25519`, `test_ecdsa_signature_verification`, `test_iso7816_padding_and_edge_bytes`, `test_argon2id_passphrase_wrapping`, `test_dual_ecdsa_and_ed25519_signatures` | AES-GCM AEAD, bit-flip `InvalidTag`, X25519+HKDF roundtrip, ECDSA & Ed25519 dual verification, 4096B ISO 7816-4 padding edge cases, Argon2id key derivation |
| `test_pipeline_reconstruction.py` | `test_full_encryption_and_lossless_reconstruction`, `test_jpeg_encryption_and_lossless_pixel_reconstruction`, `test_passphrase_locked_package_roundtrip`, `test_tampered_external_preview_reports_block_localization` | End-to-end PNG & JPG lossless BGR match, self-contained `.isxp` verification, Argon2id wrong/missing passphrase rejection, external PNG block tamper localization |
| `test_roi_and_rules.py` | `test_ocr_sensitive_masking`, `test_bare_date_and_noisy_pan_roi_detection`, `test_privacy_policy_filtering`, `test_rule_engine_findings` | Digit normalization (`BLAPTO864M → BLAPT0864M → XXXXX0864M`), bare date & noisy PAN detection, `minimal`/`standard`/`strict`/`all` policies, blur + exposure rules |
| `test_tamper.py` | `test_block_hashes_generation`, `test_tamper_localization`, `test_merkle_root_commitment` | `32×32` block count (`16` on `128×128`), synthetic patch isolation, Merkle root mutation sensitivity |
| `test_api_integration.py` | `test_api_lifecycle_flows` | Full HTTP scenario list (`8` scenarios) and `POST /api/simulation/run/SCN-01` via FastAPI `TestClient` |

### 5.2 Local Development & Build Commands

```powershell
# Backend (from parent directory of <repo-root>, or run inside <repo-root> without --app-dir)
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --app-dir Project

# Backend unit & pipeline tests (from <repo-root>)
python -m pytest backend/tests --ignore=backend/tests/test_api_integration.py -v --tb=short

# Frontend lint & production bundle (from <repo-root>\frontend)
npm run lint
npm run build
```
