# Document 4 — Application Features, User Workflows & Simulation Lab Guide

**Frontend Directory:** [`frontend/src/`](../frontend/src)  
**Simulation Backend:** [`simulation_service.py`](../backend/app/services/simulation_service.py)  
**Simulation UI:** [`SimulationLabPage.tsx`](../frontend/src/pages/SimulationLabPage.tsx)

---

## 1. User Interface & Navigation Architecture

The React frontend uses a unified **soft-sage aesthetic** (`#253a2f`, `#526b55`, `#f8faf7`, `#e6e9e2`, `#176b56`) organized into five primary navigation destinations ([Sidebar.tsx](../frontend/src/components/layout/Sidebar.tsx), [App.tsx](../frontend/src/App.tsx)):

```mermaid
flowchart LR
    O["Overview (Dashboard Metrics & Entry)"] --> A["Protect image (Analyze & Edit ROIs)"]
    A --> E["Choose what to protect (Policy + Encrypt)"]
    E --> D["Decrypt image (Verify + Reconstruct)"]
    O --> D
    O --> H["Your files (History & Purge)"]
    H -->|Reload / Re-decrypt| A
    H -->|Open Package| D
    O --> S["Simulation lab (8 Synthetic Scenarios)"]
```

---

## 2. Detailed Feature Breakdown by Page

### 2.1 Overview (`OverviewPage.tsx`)
- Hero call-to-action launching the image protection workflow.
- Live telemetry `MetricCard` counters fetched from `GET /api/history/metrics`: **Images processed**, **Sensitive areas found**, and **Images restored**.
- 3-step visual summary (`Choose an image → Review and protect → Restore or share`) plus direct jump to decryption.

### 2.2 Step 1: Analyze & Edit Sensitive Areas (`AnalyzeImagePage.tsx` + `ImageCanvas.tsx`)
- **Ingestion:** Drag-and-drop / file upload (`JPG`, `PNG`, `BMP`, `WebP`) via `POST /api/analyze/upload` (automatically EXIF/GPS-stripped) OR one-click built-in demo cards via `POST /api/analyze/sample/{name}`.
- **Interactive Canvas (`ImageCanvas.tsx`):**
  - Renders clean high-res preview scaled smoothly with zoom controls (`100%+`).
  - Overlays color-coded ROI boxes (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`).
  - **Draw box mode:** Users can click-and-drag directly over any missed area (e.g., an unusual ID layout or handwritten note) to create a `CUSTOM_SENSITIVE` (`CRITICAL`) ROI persisted to SQLite via `PUT /api/analyze/{id}/rois`.
  - **Delete button (`×`)** on each bounding box removes false positives and recalculates the live `privacy_risk_score`.
- **Utility Action:** Direct `Download original` button ([shareImage.ts](../frontend/src/services/shareImage.ts)).

### 2.3 Step 2: Select Policy, Lock Key & Create Package (`EncryptProtectPage.tsx`)
Users choose one of **5 protection strategies** and optional access control:

| Policy Option | Backend Key | Encrypted Levels | Typical Masked Regions |
|---|---|---|---|
| **Recommended** | `standard` | `HIGH`, `CRITICAL` | Portraits, ID numbers, QR codes, signatures, names, dates; leaves institutional headers visible |
| **More private** | `strict` | `MEDIUM`, `HIGH`, `CRITICAL` | Leaves only `LOW` public card boundaries/boilerplate |
| **Selected identifiers** | `minimal` | `CRITICAL` | Strictly portraits, government ID numbers, QR codes, signatures, manual boxes |
| **Select all** | `all` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` | Shields every detected text block and region except outer `DOCUMENT_BOUNDARY` |
| **Choose areas myself** | `custom` | Explicit checkbox selection (`ROI-*`) | Exact regions ticked by the user |

- **Optional Argon2id Passphrase Lock:** Leaving it blank seals the DEK via X25519 ECDH (`recip-...`); typing a passphrase removes `key_envelope` completely and binds decryption exclusively to **Argon2id (`64 MiB`, `t=3`, `p=4`)**.
- **Outputs:** Shows the visually shielded preview PNG side-by-side with explicit buttons for **`Download package (.isxp)`**, **`Download image`**, **`Share image`** (using native Web Share API when supported, falling back cleanly to download), and one-click copyable `package_id`.

### 2.4 Step 3: Verify, Pinpoint Tampering & Restore (`VerifyDecryptPage.tsx`)
Supports two symmetric decryption & verification modes:
1. **By `.isxp` File Upload (`POST /api/reconstruct/upload`):**
   - **Zero-dependency self-contained mode:** Just dropping the `.isxp` file is enough because `.isxp` v2.0.0 embeds `protected_preview_b64` verified against signed `protected_sha256`. Works even if deleted from local history or opened on another host sharing keys / passphrase.
   - **External Image Integrity Test mode:** Users can attach a separate protected `.png` alongside `.isxp` (for example, a copy edited in an image editor or received over messaging) to verify exact spatial pixel integrity!
2. **By Saved Package ID (`POST /api/reconstruct`):** Looks up stored package and local preview inside the workspace.
3. **5-Point Cryptographic Verification Strip:**
   - `Dual signatures` (`ECDSA + Ed25519` valid vs `Rejected`)
   - `Merkle block root` (`Verified` vs `Mismatch`)
   - `32×32 image blocks` (`All N intact` vs `K of N altered (X%)`)
   - `AES-256-GCM ROIs` (`M / M verified` vs `Tag mismatch`)
   - `Lossless pixel hash` (`100% match` vs `Mismatch / blocked`)
4. **Interactive Visual Tamper Localization:** When any external pixel block is modified (`tampered_block_count > 0`), clickable/hoverable red boxes mark every altered `32×32` coordinate and display its `Expected` vs `Actual` SHA-256 hash.
5. **Download & Share Guardrails:** Explicit **`Download decrypted image`** button + **`Share image`** (automatically disabled unless `is_hash_match` is verified true).

### 2.5 File History & Deletion (`HistoryAuditPage.tsx`)
Lists all processed files with thumbnail previews, processing timestamps, status badges (`analyzed`, `encrypted`, `reconstructed`), ROI counts, one-click reopen/decrypt actions, and **`Delete`** (purging all images/packages from disk, cascade-deleting SQLite records, and appending `RECORD_DELETED` to the hash chain).

---

## 3. Simulation Lab — All 8 Live Synthetic Scenarios (`SimulationLabPage.tsx`)

The **Simulation Lab** executes real backend cryptography, YOLO/CV quality rules, Merkle block hashing, and verification services on freshly synthesized **`600×380` synthetic identity cards** (`storage/simulations/fixtures/` & `artifacts/`), keeping saved user Vault records completely untouched.

| ID | Category | Steps Executed | Visual Output Rendered | Exact Pass Condition / Mechanism |
|---|---|---|---|---|
| **`SCN-01`** | Privacy & Encryption | 1. Create Synthetic Card → 2. Assess Quality & Privacy → 3. Encrypt Sensitive Areas → 4. Verify & Restore Original | **3-panel:** Input Card → Shielded Protected Copy (`4` ROIs) → Restored Original | `ECDSA + Ed25519` valid, `4/4` AES-GCM ROIs decrypted, `original_pixel_sha256` = `100%` lossless match (`verdict_passed = True`) |
| **`SCN-02`** | Image Quality | 1. Create Sharp Card → 2. Apply `29×29` Motion Blur → 3. Measure Sharpness Score → 4. Flag Blur Warning | Blurred synthetic card | Laplacian variance falls below `80.0`, triggering rule `IMG_BLUR_DETECTED` |
| **`SCN-03`** | Image Quality | 1. Create Clean Card → 2. Add Flash Glare Patch → 3. Measure Glare Ratio → 4. Flag Glare Warning | Glare-washed synthetic card | Saturated pixels (`>= 250`) exceed `12%`, triggering `IMG_GLARE_DETECTED` |
| **`SCN-04`** | Image Quality | 1. Synthesize Partial Card → 2. Inspect Present Regions → 3. Compare With Aadhaar Layout → 4. Report Missing Regions | Card lacking portrait & QR | Aadhaar layout expectations (`region_rules.yaml`) trigger `DOC_MISSING_EXPECTED_ROIS` |
| **`SCN-05`** | Privacy & Encryption | 1. Prepare 5-Tier Regions → 2. Run Minimal Policy → 3. Run Standard Policy → 4. Run Strict Policy | **3-panel:** 5-Tier Input → Minimal (`1` area) → Strict (`4` areas) | Deterministic scaling verified: `minimal=1 < standard=3 < strict=4` |
| **`SCN-06`** | Tamper Detection | 1. Shield Card & Hash `228` (`32×32`) Blocks → 2. Overwrite `50×50` px patch at `(200, 200)` → 3. Rehash All Blocks → 4. Highlight Tampered Blocks | **3-panel + Interactive Red 32×32 Grid:** click/hover red boxes to inspect signed vs actual SHA-256 | Exact `32×32` altered block count & `%` pinpointed via `TamperService.verify_tampering` without leaking ROI ciphertexts |
| **`SCN-07`** | Tamper Detection | 1. Encrypt Sensitive ROI (`AES-256-GCM + AAD`) → 2. Flip 1 byte in `ciphertext_hex` → 3. Verify 128-bit GCM Tag → 4. Block Pixel Decryption | Input & protected copies | `AESGCM.decrypt` raises `InvalidTag`; stops upfront with `TAMPERED_ROI_PAYLOAD` |
| **`SCN-08`** | Tamper Detection | 1. Sign Canonical Manifest (`ECDSA + Ed25519`) → 2. Zero first `32` bytes of `signature_hex` → 3. Run `verify_manifest_dual` → 4. Block Reconstruction | Input & protected copies | `verify_manifest_dual` returns `False`; blocks key unwrap immediately with `INVALID_SIGNATURE` |

---

## 4. Document Index (How All 4 Technical Documents Fit Together)

1. **[01_Cryptography_and_Security_Architecture.md](./01_Cryptography_and_Security_Architecture.md):** Mathematical primitives, ISO 7816-4 padding, AES-GCM AAD, X25519+HKDF, Argon2id, dual ECDSA+Ed25519, Merkle block grids, audit hash-chaining, `.isxp` schema, and threat model.
2. **[02_YOLO26n_Model_Training_and_AI_Evaluation.md](./02_YOLO26n_Model_Training_and_AI_Evaluation.md):** Datasets, preparation notebooks, Kaggle training hyperparameters, 99-epoch loss/metric progression, validation/test PR & F1 curves, real-world detection outputs, embedded graphs, and post-YOLO CV/OCR pipeline.
3. **[03_System_Architecture_API_and_Database_Reference.md](./03_System_Architecture_API_and_Database_Reference.md):** Backend services, REST endpoints, Pydantic schemas, SQLite ER schema, YAML rules, risk-scoring math, and automated pytest coverage.
4. **[04_Application_Features_User_Flows_and_Simulation_Lab.md](./04_Application_Features_User_Flows_and_Simulation_Lab.md):** UI navigation, manual ROI editing, 5 policy modes, decrypt/tamper workflows, and complete trace of all 8 Simulation Lab scenarios.
