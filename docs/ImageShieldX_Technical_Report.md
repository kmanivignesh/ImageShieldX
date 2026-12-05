# ImageShieldX — Complete System Architecture, AI/YOLO Training & Cryptographic Engineering Report

> **Purpose of This Document:** A complete, implementation-exact reference covering the **ImageShieldX** application codebase (`Project/`), **YOLO26n model training pipeline & empirical results** (`identify_ImageShieldX_YOLO26_Results/` and Jupyter notebooks), **hybrid cryptography & tamper-detection protocols**, **application workflows**, and **simulation scenarios**. Written for engineering reviewers, academic/cryptography evaluation, and downstream Large Language Models (LLMs) that need exact symbols, data structures, and security invariants without reading every file.

---

## 1. Executive Summary

**ImageShieldX** is an adaptive, privacy-preserving identity document protection and integrity-verification framework. Traditional full-file image encryption hides an entire document as opaque ciphertext, making visual workflow triage impossible without decrypting everything. Conversely, naive visual redaction/blurring permanently destroys biometric and textual pixels and offers zero cryptographic authenticity.

ImageShieldX resolves both problems via **Selective Region-of-Interest (ROI) Hybrid Encryption + Lossless Pixel Reconstruction + Spatial Merkle/Block Tamper Localization**:

1. **Automated Multi-Modal PII Localization:** A custom-trained **YOLO26n** document detector (`models/best.pt`), **EasyOCR**, **OpenCV Haar Cascade**, **QR Code detector**, and **connected-component signature stroke detector** automatically locate sensitive regions (`FACE_PORTRAIT`, `ID_NUMBER`, `QR_CODE`, `SIGNATURE`, `NAME_FIELD`, `DATE_FIELD`), plus user-drawn manual ROIs.
2. **Policy-Driven Adaptive Protection:** Depending on sensitivity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) and chosen protection policy (`minimal`, `standard`, `strict`, `all`, `custom`), only sensitive pixel crops are extracted and shielded visually with an opaque sage mask strictly confined to `[y1:y2, x1:x2]`. Non-sensitive context remains readable.
3. **Authenticated Hybrid Cryptography (v2.0.0 `.isxp` Package):**
   - Each sensitive ROI crop is encoded losslessly to PNG, padded to **4096-byte fixed buckets** via **ISO/IEC 7816-4**, and encrypted using **AES-256-GCM** with a fresh 256-bit Data Encryption Key (DEK), 96-bit CSPRNG nonce, and canonical **Additional Authenticated Data (AAD)** binding package, ROI ID, type, and bounding-box coordinates.
   - The session DEK is protected under either **Ephemeral X25519 ECDH + HKDF-SHA256 + AES-256-GCM** (key-agreement mode) or memory-hard **Argon2id (64 MiB, t=3, p=4) + AES-256-GCM** (passphrase lock mode).
   - A **32×32 pixel block SHA-256 grid** and **domain-separated SHA-256 Merkle tree root** commit to every spatial block of the protected preview image.
   - The entire canonical JSON manifest is signed with **dual asymmetric signatures: ECDSA (SECP256R1 / SHA-256) + Ed25519 (RFC 8032)**.
   - Every security operation is recorded in an append-only, hash-chained SQLite audit log (`prev_event_hash` → `event_hash`).
4. **Authorized Bit-Exact Restoration:** Authorized decryptors verify dual signatures → verify Merkle commitment → unwrap the DEK → verify 32×32 block integrity (localizing any external visual tampering to exact 32×32 coordinates) → verify AES-GCM tags & AAD → unpad & restore ROI crops cleanly into the matrix, confirming **100% pixel-matrix SHA-256 fidelity** (`original_pixel_sha256`) even for `.jpg` / `.webp` inputs.

---

## 2. System Architecture & Repository Layout

### 2.1 High-Level Workspace Map

```text
<workspace-root>\
├── ImageShieldX_Local_IdentityCard_Preprocessing.ipynb   # Cleans & stratified-splits 5-class ID dataset (60:20:20)
├── ImageShieldX_KYC_Dataset_Inspection.ipynb             # Audits 4-class Roboflow KYC dataset (7,273 images)
├── ImageShieldX_Prepare_KYC_for_YOLO26.ipynb             # Converts mixed polygon/bbox labels to strict YOLO detection
├── inspect_kyc_dataset.py                                # Standalone inspection script generating inspection_report.txt
├── identity-card-classifier.v1i.yolo26/                  # Raw 5-class dataset (220 images)
├── identity-card-classifier.v1i.yolo26_prepared_60_20_20/# Stratified split dataset (131 train / 45 val / 44 test)
├── KYC DOCUMENTS.v1i.yolo26/                             # Raw 4-class KYC dataset (7,273 images)
├── KYC DOCUMENTS.v1i.yolo26_prepared_detection/          # Prepared 4-class detection dataset (7,273 images, 7,274 boxes)
├── identify_ImageShieldX_YOLO26_Results/                 # Kaggle training run outputs, graphs, CSVs, checkpoints
│   └── ImageShieldX_YOLO26_Results/
│       ├── training_metrics_copy.csv
│       ├── identity_card_yolo26n/                        # args.yaml, results.csv, graphs, weights/best.pt
│       ├── validation_best_checkpoint/                   # Val split PR/F1/P/R/confusion evaluations on best.pt
│       ├── test_best_checkpoint/                         # Test split PR/F1/P/R/confusion evaluations on best.pt
│       └── real_world_data/                              # 9 real-world test photos + detection_results.csv + best.pt
└── Project/                                              # Production Web Application (Git repo pushed to GitHub)
    ├── backend/
    │   ├── requirements.txt
    │   ├── app/
    │   │   ├── main.py                                   # FastAPI app, SQLite migrations, static mounts, SPA fallback
    │   │   ├── config.py                                 # Paths, CUDA/CPU selection, crypto key paths, constants
    │   │   ├── api/                                      # REST routers (health, analysis, crypto, reconstruction, simulation, history)
    │   │   ├── database/                                 # SQLAlchemy engine & 6 ORM tables
    │   │   ├── rules/                                    # 5 declarative YAML rule/policy files
    │   │   ├── schemas/                                  # Pydantic request/response contracts
    │   │   └── services/                                 # 12 core business, CV/OCR, rule, & cryptographic services
    │   └── tests/                                        # 5 pytest modules (18 core unit/pipeline tests + integration test)
    ├── frontend/                                         # React 19 + TypeScript 6 + Tailwind v4 + Vite 8 + oxlint
    │   └── src/
    │       ├── App.tsx, types/index.ts, services/api.ts, services/shareImage.ts
    │       ├── components/{canvas,common,layout}/
    │       └── pages/{Overview,AnalyzeImage,EncryptProtect,VerifyDecrypt,HistoryAudit,SimulationLab}Page.tsx
    ├── models/best.pt                                    # Deployed YOLO26n weights (5,449,285 bytes; identical to trained best.pt)
    ├── sample_data/                                      # Ignored in git; local evaluation sample cards
    └── storage/                                          # Ignored in git; keys, SQLite DB, uploads, previews, .isxp packages, simulations
```

### 2.2 End-to-End Architecture Diagram

```mermaid
flowchart LR
    subgraph FE["Frontend (React 19 + TypeScript + Vite 8)"]
        UI["Pages: Overview, Protect Image, Decrypt Image, Your Files, Simulation Lab"]
        Canvas["ImageCanvas (Zoom + Interactive Draw/Delete ROI)"]
        UI --> Canvas
    end

    subgraph API["FastAPI Backend (backend/app/main.py)"]
        RA["routes_analysis (/api/analyze)"]
        RC["routes_crypto (/api/crypto)"]
        RR["routes_reconstruction (/api/reconstruct)"]
        RS["routes_simulation (/api/simulation)"]
        RH["routes_history (/api/history)"]
        RL["routes_health (/api/health)"]
    end

    subgraph CV["AI, CV & Rule Pipeline"]
        Q["QualityService (Blur, Glare, Res)"]
        Y["ModelService (YOLO26n best.pt)"]
        O["OCRService (EasyOCR + Digit Norm + Masking)"]
        ROI["ROIService (Haar Face, QR, Signature, Regex)"]
        RE["RuleEngine (5 YAML Rule Files)"]
        RK["RiskService (0-100 Explainable Score)"]
    end

    subgraph CRYPTO["Cryptographic & Integrity Core"]
        PR["PrivacyService (minimal / standard / strict / all / custom)"]
        CS["CryptoService (AES-256-GCM, ISO 7816-4, X25519+HKDF, Argon2id, ECDSA+Ed25519)"]
        TS["TamperService (32x32 SHA-256 Blocks + Merkle Root)"]
        PK["PackagingService (.isxp v2.0.0 Builder)"]
        RCV["ReconstructionService (Verify -> Unwrap -> Decrypt -> Match)"]
        AU["AuditService (Hash-Chained SQLite Events)"]
    end

    UI <--> API
    RA --> Q --> Y --> O --> ROI --> RE --> RK
    RC --> PK
    PK --> PR
    PK --> CS
    PK --> TS
    RR --> RCV
    RCV --> CS
    RCV --> TS
    RA --> AU
    RC --> AU
    RR --> AU
    RS --> PK
    RS --> RCV
```

---

## 3. AI / YOLO Model Training, Datasets & Empirical Results

### 3.1 Training Datasets & Preparation Notebooks

Two distinct datasets exist in the workspace:

#### Dataset A — Trained Identity Card Classifier / Detector (`identity_card_yolo26n`)
- **Preparation Notebook:** ImageShieldX_Local_IdentityCard_Preprocessing.ipynb
- **Raw Dataset:** `identity-card-classifier.v1i.yolo26/` (Roboflow workspace `aanish-jxkbd`, project `identity-card-classifier-v6uqh`, version `1`, CC BY 4.0) containing **220 total images** (`120` in `train`, `100` in `valid`, no `test` split on disk; `0` missing labels, `0` unreadable images, `0` annotation issues).
- **Stratified Split Preparation:** Using `seeded-greedy-multilabel` (`RANDOM_SEED = 42`), the preprocessing notebook pooled and re-split the 220 images into **60% / 20% / 20%** (`identity-card-classifier.v1i.yolo26_prepared_60_20_20/data.yaml`):

| Class ID | Class Name | Total Instances | Train (131 imgs / 59.5%) | Valid (45 imgs / 20.5%) | Test (44 imgs / 20.0%) |
|---:|---|---:|---:|---:|---:|
| `0` | `aadhar` | 42 | 25 | 8 | 9 |
| `1` | `driver-license` | 59 | 35 | 12 | 12 |
| `2` | `pan` | 38 | 23 | 8 | 7 |
| `3` | `passport` | 19 | 11 | 4 | 4 |
| `4` | `voter` | 62 | 37 | 13 | 12 |
| **Total** | **5 Classes** | **220** | **131** | **45** | **44** |

#### Dataset B — Secondary KYC Document Corpus (Prepared for Detection Only)
- **Inspection & Preparation Files:** inspect_kyc_dataset.py, ImageShieldX_KYC_Dataset_Inspection.ipynb, ImageShieldX_Prepare_KYC_for_YOLO26.ipynb.
- **Raw & Prepared Dataset:** `KYC DOCUMENTS.v1i.yolo26/` → `KYC DOCUMENTS.v1i.yolo26_prepared_detection/` (Roboflow `abc-4rfex / kyc-documents`, CC BY 4.0), **7,273 images** stretched to `640 × 640` (`train: 5,092`, `val: 1,454`, `test: 727`).
- **Label Cleanup:** Inspection found `7,208` standard 5-value YOLO detection rows plus `66` polygon segmentation rows (`11–19` coordinates). The preparation notebook converted those polygons to axis-aligned enclosing bounding boxes (`xmin, ymin, xmax, ymax → xc, yc, w, h`), producing **7,274 valid detection boxes** with **0 rejected rows**:
  - Class distribution (`class_counts.csv`): `0: PaySlip (525)`, `1: bankstatement (3,977)`, `2: drivinglicense (583)`, `3: voterid (2,189)`.
  - *Important Note:* No trained checkpoint from this 4-class KYC corpus exists inside `identify_ImageShieldX_YOLO26_Results`; the deployed model (`Project/models/best.pt`) is strictly the 5-class `identity_card_yolo26n` model.

### 3.2 Model Architecture & Kaggle Training Configuration

- **Training Output Directory:** `identify_ImageShieldX_YOLO26_Results/ImageShieldX_YOLO26_Results/identity_card_yolo26n/`
- **Verified Exact Weight Identity:** `identity_card_yolo26n/weights/best.pt`, `real_world_data/identify_documents_best.pt`, and `Project/models/best.pt` are byte-identical (`5,449,285` bytes, SHA-256 prefix `fb9cdc55b88a0bfe`).

| Parameter | Value Logged (`args.yaml` & `best.pt`) | Notes |
|---|---|---|
| Base Architecture | `yolo26n.pt` (`yolo26n.yaml`, scale `n`) | End-to-end anchor-free detection (`end2end: True`, `reg_max: 1`, `nc: 5`) |
| Ultralytics Version | `8.4.183` | Trained on Kaggle (`device: '0'`, `/kaggle/working/...`), `2026-10-20` |
| Input Resolution & Batch | `imgsz: 640`, `batch: 16`, `workers: 2` | `amp: True`, `seed: 42`, `deterministic: True` |
| Epochs & Early Stopping | Configured `epochs: 100`, `patience: 20` | Stopped at **Epoch 99** (`257.97 s` total); **Best at Epoch 79** (`208.94 s`) |
| Optimizer & Learning Rate | `AdamW` (resolved from `optimizer: auto`) | Resolved `lr0: 0.001111` (peaks at `lr/pg0 = 0.001078` at epoch 4), `lrf: 0.01`, `warmup_epochs: 3.0`, `weight_decay: 0.0005` |
| Loss Weights | `box: 7.5`, `cls: 0.5`, `dfl: 1.5`, `dis: 6.0` | Evaluation `iou: 0.7`, `max_det: 300`, `close_mosaic: 10` |
| Data Augmentations | `mosaic: 1.0`, `erasing: 0.4`, `fliplr: 0.5`, `scale: 0.5`, `translate: 0.1`, `hsv_h: 0.015`, `hsv_s: 0.7`, `hsv_v: 0.4`, `randaugment` | No vertical flip (`flipud: 0.0`), rotation (`0.0`), or mixup (`0.0`) |

### 3.3 Quantitative Training, Validation, Test & Real-World Metrics

#### A. Epoch-Level Training/Validation Progress (`results.csv`)

| Milestone | Epoch | Precision `P(B)` | Recall `R(B)` | `mAP@50(B)` | `mAP@50-95(B)` | Val Box Loss | Val Cls Loss | Val L1 Loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Best Checkpoint (`best.pt`)** | **79** | **0.98226** | **0.92623** | **0.96612** | **0.90938** | 0.56422 | 0.35659 | 0.01884 |
| Final Epoch (Early Stop) | 99 | 0.97382 | 0.93462 | 0.95634 | 0.88693 | 0.54691 | 0.34758 | 0.01779 |
| Peak `mAP@50(B)` | 38 | 0.92066 | 0.94297 | **0.97500** | 0.84236 | — | — | — |
| Peak Precision | 53 | **0.98587** | 0.92157 | 0.96296 | 0.84299 | — | — | — |
| Peak Recall | 30 | 0.91974 | **0.96473** | 0.96957 | 0.85020 | — | — | — |

#### B. Per-Class & Aggregate PR / F1 Curve Evaluation on `best.pt`

| Evaluation Split | All Classes `mAP@0.5` | `aadhar` | `driver-license` | `pan` | `passport` | `voter` | Peak `F1` Score @ Conf | Peak `P` / Peak `R` |
|---|---:|---:|---:|---:|---:|---:|---|---|
| End-of-Training (`identity_card_yolo26n`) | **0.966** | 0.995 | 0.856 | 0.995 | 0.995 | 0.990 | **0.95** @ `0.771` | `1.00 @ 1.000` / `0.98 @ 0.000` |
| **Validation Split (`validation_best_checkpoint`)** | **0.970** | 0.995 | 0.873 | 0.995 | 0.995 | 0.990 | **0.95** @ `0.810` | `1.00 @ 1.000` / `0.98 @ 0.000` |
| **Held-Out Test Split (`test_best_checkpoint`, 44 imgs)** | **0.976** | 0.995 | 0.995 | 0.995 | 0.945 | 0.952 | **0.95** @ `0.780` | `1.00 @ 1.000` / `0.99 @ 0.000` |

> [!NOTE]
> **Confusion Matrix Interpretation vs. Confidence Threshold:** At Ultralytics' low default confusion-matrix plotting confidence, extra low-confidence background proposals appear along the `background` column (yielding raw diagonal rates on test of `aadhar 0.56`, `driver-license 0.17`, `pan 0.43`, `passport 0.50`, `voter 0.42`). However, the **BoxF1 curve proves F1 peaks at `0.95` around confidence `0.771–0.810`**, and production inference filters using `DEFAULT_CONF_THRESHOLD = 0.25` and selects `highest_conf` in `ModelService.predict_document`.

#### C. Real-World Inference Verification (`real_world_data/results/detection_results.csv`)
Evaluated on **9 real-world identity card photographs** (`test_image1.jpeg`–`test_image_8.jpeg`, `test_image9.jpeg`) at `conf = 0.25`, `imgsz = 640`:
- **Detection Rate:** **9 / 9 images (100%)** yielded valid card detections (`14` total boxes across all photos).
- **Confidence Range:** `0.94338` (`aadhar`, `test_image1.jpeg`), `0.93124` (`driver-license`, `test_image_8.jpeg`), `0.92947` (`aadhar`, `test_image4.jpeg`), `0.86842` (`aadhar`, `test_image2.jpeg`), `0.86375` (`aadhar`, `test_image6.jpeg`), `0.74805` (`pan`, `test_image3.jpeg`), `0.70675` (`driver-license`, `test_image7.jpeg`), `0.6426` (`driver-license`, `test_image9.jpeg`), `0.36774` (`driver-license`, `test_image5.jpeg`).

### 3.4 Key Training & Evaluation Graphs

![Training and validation loss curves and mAP progression over 99 epochs](./graphs/train_results.png)

````carousel
![Training split label distribution across the 5 ID card classes](./graphs/train_labels.jpg)
<!-- slide -->
![Validation split Precision-Recall curve (all classes 0.970 mAP@0.5)](./graphs/val_BoxPR_curve.png)
<!-- slide -->
![Held-out test split Precision-Recall curve (all classes 0.976 mAP@0.5)](./graphs/test_BoxPR_curve.png)
<!-- slide -->
![Box F1-Confidence curve peaking at 0.95 around confidence 0.771](./graphs/train_BoxF1_curve.png)
<!-- slide -->
![Normalized confusion matrix on held-out test split](./graphs/test_confusion_matrix_normalized.png)
<!-- slide -->
> *Note: Sample ID card detection thumbnail omitted from repository docs to avoid publishing identity document PII.*
````

---

## 4. Cryptographic Architecture & Security Engineering (Core Focus)

ImageShieldX implements **defense-in-depth cryptography** using Python's `cryptography` (`>=41.0.0`) HAZMAT primitives ([crypto_service.py](../backend/app/services/crypto_service.py)), packaging ([packaging_service.py](../backend/app/services/packaging_service.py)), spatial integrity ([tamper_service.py](../backend/app/services/tamper_service.py)), reconstruction ([reconstruction_service.py](../backend/app/services/reconstruction_service.py)), and hash-chained auditing ([audit_service.py](../backend/app/services/audit_service.py)).

### 4.1 Cryptographic Primitive Inventory

| Security Layer | Algorithm / Construction | Parameters & Encoding | Module / Symbol |
|---|---|---|---|
| **ROI Authenticated Encryption** | **AES-256-GCM** | `256`-bit CSPRNG DEK (`os.urandom(32)`), `96`-bit nonce (`os.urandom(12)`), `128`-bit GCM tag, canonical JSON AAD | `CryptoService.encrypt_roi_bytes` |
| **Traffic-Analysis Mitigation** | **ISO/IEC 7816-4 Bucket Padding** | `PAD_BUCKET_SIZE = 4096` bytes (`0x80` delimiter + `0x00` zero bytes to nearest multiple of `4096`) | `CryptoService.pad_iso7816_4` / `unpad_iso7816_4` |
| **Key Encapsulation (Mode A)** | **Ephemeral X25519 ECDH + HKDF-SHA256 + AES-256-GCM** | Fresh per-package X25519 keypair, `16`-byte random salt, `info = b"imageshieldx-v1-dek-wrapping"`, `32`-byte KWK, `aad = b"imageshieldx-session-dek"` | `CryptoService.protect_session_key` / `unwrap_session_key` |
| **Passphrase Wrapping (Mode B)** | **Argon2id + AES-256-GCM** | `memory_cost = 65536` KiB (64 MiB), `iterations = 3`, `lanes = 4`, `16`-byte salt, `ad = b"imageshieldx-v2-passphrase"`, `aad = b"imageshieldx-passphrase-dek"` | `CryptoService.protect_session_key_with_passphrase` |
| **Dual Digital Signatures** | **ECDSA SECP256R1 (SHA-256)** + **Ed25519 (RFC 8032)** | DER-encoded ECDSA signature + `64`-byte deterministic Ed25519 signature over canonical compact JSON (`sort_keys=True, separators=(',',':')`) | `CryptoService.sign_manifest`, `sign_manifest_ed25519`, `verify_manifest_dual` |
| **Spatial Block Commitment** | **32×32 Pixel Block SHA-256 Grid + Binary Merkle Tree** | Row-major `32×32` px BGR blocks; domain-separated tree: `0x00 || x:y:w:h:digest` (leaves), `0x01 || L || R` (internal nodes) | `TamperService.compute_block_hashes`, `compute_merkle_root` |
| **Lossless Pixel Integrity** | **File SHA-256 + Canonical BGR Matrix SHA-256** | `original_sha256` (raw upload) & `original_pixel_sha256` (`np.ascontiguousarray(img_bgr).tobytes()`) | `PackagingService`, `ReconstructionService` |
| **Immutable Security Logging** | **Hash-Chained Audit Ledger** | Sequential SHA-256 chain from `"GENESIS"` (`prev_event_hash` → `event_hash`) + automatic key/secret redaction | `AuditService.log_event`, `verify_chain` |

### 4.2 Persistent Workspace Keys & Metadata Stripping

1. **EXIF/GPS Scrubbing on Upload ([routes_analysis.py](../backend/app/api/routes_analysis.py#L26-L51)):**
   - Before any file hits the disk or hashes are computed, `_strip_exif_and_save` loads the uploaded bytes via PIL, applies `ImageOps.exif_transpose(img)`, and re-encodes purely pixel data into `PNG`, `JPEG` (`quality=95`), `BMP`, or `WEBP` — stripping camera EXIF, GPS location tags, and device serial numbers.
2. **Persistent Workspace Identity Keys (`storage/keys/`):**
   - On initialization, `CryptoService._initialize_keys()` loads (or generates with CSPRNG) three PKCS#8 PEM private keys and SPKI PEM public keys:
     - `recipient_x25519_{private,public}.key` (fingerprint prefix `recip-`)
     - `signer_ecdsa_{private,public}.key` (`SECP256R1`, prefix `ecdsa-`)
     - `signer_ed25519_{private,public}.key` (`Ed25519`, prefix `ed25519-`)
   - Fingerprints are computed as `<prefix>-SHA256(DER(SubjectPublicKeyInfo))[:12]`. Note that `recipient_public_key_pem` can be overridden per package so a sender can seal a package specifically for another recipient's X25519 public key.

### 4.3 Selective ROI Encryption & Protection Protocol (Step-by-Step)

```mermaid
sequenceDiagram
    autonumber
    participant User as User / Caller
    participant Pkg as PackagingService
    participant Cry as CryptoService
    participant Tmp as TamperService

    User->>Pkg: create_protected_package(image, rois, policy, passphrase?, recip_pub?)
    Pkg->>Cry: generate_dek() -> 256-bit DEK
    loop For each selected ROI (excluding DOCUMENT_BOUNDARY)
        Pkg->>Pkg: Crop img_bgr[y1:y2, x1:x2] -> lossless PNG bytes
        Pkg->>Pkg: Build AAD = {package_id, roi_id, roi_type, bbox, width, height, pad_bucket: 4096}
        Pkg->>Cry: pad_iso7816_4(png_bytes, 4096) -> multiple of 4096B
        Cry->>Cry: AESGCM(DEK).encrypt(96-bit nonce, padded, canonical_json(AAD))
        Pkg->>Pkg: Paint sage shield mask strictly inside [y1:y2, x1:x2]
    end
    Pkg->>Tmp: compute_block_hashes(protected_img, 32) -> N blocks
    Pkg->>Tmp: compute_merkle_root(block_hashes) -> root
    alt Passphrase provided
        Pkg->>Cry: Argon2id(passphrase, 16B salt, 64MiB, t=3, p=4) -> KWK -> AESGCM_wrap(DEK)
    else Asymmetric X25519 mode
        Pkg->>Cry: Ephemeral X25519 ECDH -> HKDF-SHA256(salt, info) -> KWK -> AESGCM_wrap(DEK)
    end
    Pkg->>Cry: Dual-sign canonical manifest: ECDSA-SECP256R1(SHA-256) + Ed25519
    Pkg-->>User: Self-contained .isxp v2.0.0 JSON (includes protected_preview_b64) + preview PNG
```

#### Why ISO/IEC 7816-4 Fixed-Bucket Padding (`4096` Bytes) Matters
PNG compression size varies with visual entropy (a dense face portrait compresses differently from a flat signature or blank region). Without padding, ciphertext byte length leaks side-channel information about ROI dimensions and pixel entropy. Padding every encoded ROI PNG crop with `data || 0x80 || 0x00*` up to `4096`-byte buckets (`PAD_BUCKET_SIZE = 4096`) flattens ciphertext lengths across regions while remaining trivially and unambiguously reversible (`unpad_iso7816_4`) — including edge cases where the raw payload itself ends in `0x00` or `0x80` (verified in `test_iso7816_padding_and_edge_bytes`).

#### Canonical AAD Anti-Swap & Anti-Relocation Binding
Each encrypted ROI's `aad` JSON (`sort_keys=True`) cryptographically binds:
```json
{
  "bbox": [35, 90, 165, 250],
  "height": 160,
  "package_id": "PKG-3B9421D60D5D",
  "pad_bucket": 4096,
  "roi_id": "ROI-01",
  "roi_type": "FACE_PORTRAIT",
  "width": 130
}
```
If an attacker transplants an encrypted ciphertext from one package to another, swaps `ROI-01` (`FACE_PORTRAIT`) with `ROI-02` (`ID_NUMBER`), or modifies `bbox` dimensions to trigger a buffer mismatch during OpenCV slicing, **AES-256-GCM tag verification raises `InvalidTag` before a single byte of plaintext is produced**.

### 4.4 Dual Key Protection: X25519+HKDF vs. Argon2id Passphrase Lock

1. **Asymmetric Key Agreement (`key_mode = "x25519"`):**
   - Uses a fresh ephemeral X25519 private key `sk_e` per package (giving per-package forward uniqueness even if `DEK` compromises never cross packages).
   - Shared secret $S = \text{X25519}(sk_e, pk_R)$ is passed into `HKDF(SHA256, length=32, salt=16B, info=b"imageshieldx-v1-dek-wrapping")` to derive a `256`-bit Key-Wrapping Key (`KWK`).
   - `DEK` is wrapped using `AES-256-GCM(KWK, nonce=12B, ad=b"imageshieldx-session-dek")`.
2. **Memory-Hard Passphrase Wrapping (`key_mode = "passphrase"`):**
   - When the user enters a passphrase, **no workspace X25519 envelope is written** (`key_envelope = None`, `public_key_id = "argon2id-passphrase"`), ensuring nobody without the passphrase — not even the host's X25519 private key — can unwrap the DEK.
   - `Argon2id` executes with **64 MiB RAM (`65536 KiB`), 3 iterations, 4 parallel lanes**, domain separator `ad=b"imageshieldx-v2-passphrase"`, and `16`-byte random salt.
   - On unwrap, parameter bounds are clamped (`iterations ∈ [1,10]`, `lanes ∈ [1,16]`, `memory_cost ∈ [8192, 262144] KiB`) to prevent crafted-manifest resource-exhaustion (DoS) attacks. Wrong passphrases fail AES-GCM unwrap with `INVALID_PASSPHRASE` (`InvalidTag`).

### 4.5 Dual Signatures, Merkle Block Tree & Verification Gate Order

An `.isxp` v2.0.0 manifest separates signed commitments from signature & embedded preview fields. Before signing or verifying (`verify_manifest_dual`), `ReconstructionService` strips `signature_hex`, `ed25519_signature_hex`, and `protected_preview_b64`, serializes the remainder with `sort_keys=True, separators=(',', ':')`, and executes **strictly ordered fail-closed gates**:

| Gate Order | Check Performed | Cryptography / Logic | Failure Status Code (Fail-Closed / Alert) |
|---:|---|---|---|
| **1. Dual Signatures** | Verify **ECDSA SECP256R1** AND **Ed25519** signatures over canonical manifest | If **either** fails, halt immediately before touching keys, Merkle tree, or pixels | `INVALID_SIGNATURE` |
| **2. Merkle Root** | Recompute binary Merkle root over manifest `block_hashes` and compare to `block_merkle_root` | Domain-separated SHA-256 tree (`0x00` leaves, `0x01` internal nodes) | `INVALID_MERKLE_COMMITMENT` |
| **3. Key Unwrap** | Unwrap `256`-bit DEK via Argon2id passphrase or X25519 ECDH + HKDF-SHA256 | Missing passphrase → `PASSPHRASE_REQUIRED`; wrong passphrase → `INVALID_PASSPHRASE`; wrong key → `UNAUTHORIZED_KEY_ERROR` | `PASSPHRASE_REQUIRED` / `INVALID_PASSPHRASE` / `UNAUTHORIZED_KEY_ERROR` |
| **4. Preview Authenticity & 32×32 Block Localization** | Load preview (`protected_image_bytes` → verified `protected_preview_b64` vs `protected_sha256` → disk path); rehash all `32×32` BGR blocks | Embedded payload mismatch halts (`TAMPERED_PREVIEW_PAYLOAD`); external altered PNG populates `tamper_map` identifying exact altered `[x, y, w, h]` blocks | `TAMPERED_PREVIEW_PAYLOAD` or populates `tamper_map` (`tampered_block_count > 0`) |
| **5. ROI AEAD Decryption** | Decrypt each `encrypted_rois` entry via AES-256-GCM + AAD; unpad ISO 7816-4 (`4096`B); restore crop into `[by1:by2, bx1:bx2]` | Any bit flip in ciphertext, nonce, tag, or AAD triggers `InvalidTag` and blocks pixel release | `TAMPERED_ROI_PAYLOAD` |
| **6. Lossless Pixel Digest** | Compare reconstructed contiguous BGR array SHA-256 against `original_pixel_sha256` (fallback: `original_sha256`) | Confirms **100% bit-for-bit matrix equality** across PNG, JPG, BMP, and WebP originals | `RECONSTRUCTED` (`is_hash_match=True`) vs `RECONSTRUCTED_PARTIAL_HASH_MISMATCH` |

#### Why Both File SHA-256 and Canonical BGR Matrix SHA-256 Exist
When a user uploads a lossy JPEG (`.jpg`) or `.webp`, OpenCV decodes it into an uncompressed BGR matrix `img_bgr`. Protected ROI crops are stored inside AES-256-GCM as lossless `.png` patches, and the restored output is saved as lossless `reconstructed_<PKG>.png`. Re-encoding pixels to JPEG would alter pixel values, while comparing PNG file bytes against the original `.jpg` container bytes would falsely fail even when every single decoded pixel matches 100%. Comparing `SHA-256(np.ascontiguousarray(img_bgr).tobytes())` proves mathematically that **100% of restored RGB/BGR pixels are bit-identical to the decoded original** (`test_jpeg_encryption_and_lossless_pixel_reconstruction`).

### 4.6 Tamper-Evident Audit Hash Chain

Every significant event (`IMAGE_ANALYSIS`, `ROI_EDITED`, `PACKAGE_ENCRYPTED`, `IMAGE_RECONSTRUCTED`, `RECONSTRUCTION_BLOCKED`, `SIMULATION_EXECUTED`, `RECORD_DELETED`) calls `AuditService.log_event()`:
- Redacts any key in `details` containing `"private"`, `"secret"`, `"password"`, or `"passphrase"` as `"[REDACTED_SECURITY_PARAMETER]"`.
- Computes `event_hash = SHA-256(canonical_json({prev_event_hash, event_type, severity, actor, analysis_id, package_id, description, details_json, created_at}))` chained from `"GENESIS"`.
- `/api/health/status` continuously executes `audit_service.verify_chain()` across all chained rows and flags any database row alteration (`broken_id`).

### 4.7 Threat Model Summary Matrix

| Attack / Threat Vector | Cryptographic Defense | Observed Outcome |
|---|---|---|
| Unauthorized recipient tries decrypting `.isxp` | Ephemeral X25519 + HKDF-SHA256 or Argon2id passphrase lock | Fails AES-GCM key unwrap (`UNAUTHORIZED_KEY_ERROR` / `INVALID_PASSPHRASE`) |
| Dictionary / brute-force attack on passphrase-locked `.isxp` | Argon2id (`64 MiB` memory-hard, `t=3`, `p=4`, random 16B salt) | Memory-bound key derivation slows GPU/ASIC cracking |
| Attacker modifies policy, dimensions, or ROI list in `.isxp` | Dual ECDSA SECP256R1 + Ed25519 signatures over canonical JSON | Rejected upfront (`INVALID_SIGNATURE`) before key unwrap |
| Attacker flips 1 byte in encrypted ROI ciphertext or swaps ROIs | AES-256-GCM `128`-bit authentication tag + AAD (`package_id`, `roi_id`, `bbox`) | `InvalidTag` caught (`TAMPERED_ROI_PAYLOAD`), zero pixels released |
| Analyst infers ROI size/entropy from ciphertext length | ISO/IEC 7816-4 fixed `4096`-byte bucket padding | Ciphertexts align to `4096`-byte boundaries |
| External actor edits unencrypted part of protected preview PNG | `32×32` block SHA-256 grid + Merkle root (`TamperService.verify_tampering`) | Exact `(x, y)` red overlay grid pinpoints modified pixels & percentage |
| Malicious actor deletes or alters an SQLite audit log row | Hash-chained `audit_events` (`prev_event_hash` → `event_hash`) | `audit_service.verify_chain()` returns `valid=False` with `broken_id` |

---

## 5. Computer Vision, OCR, Declarative Rules & Privacy Scoring

### 5.1 Multi-Modal ROI Extraction ([roi_service.py](../backend/app/services/roi_service.py), [ocr_service.py](../backend/app/services/ocr_service.py))

1. **YOLO Document Classifier/Locator (`ModelService`):** Identifies document type (`aadhar`, `driver-license`, `pan`, `passport`, `voter`) and full card bounding box (`DOCUMENT_BOUNDARY`, `LOW` sensitivity).
2. **Face Portrait Detector (`ROIService`):** Runs OpenCV `haarcascade_frontalface_default.xml` on histogram-equalized grayscale (`minNeighbors=4`, `minSize=8%`), padding boxes by `+14%` (`FACE_PORTRAIT`, `CRITICAL`). Falls back to document-class layout priors (`layout_prior`, `conf=0.75`) when no Haar face matches.
3. **2D QR Code Detector:** Runs `cv2.QRCodeDetector().detectAndDecodeMulti()` (`QR_CODE`, `CRITICAL`).
4. **Signature Stroke Cluster Detector:** Evaluates adaptive Gaussian thresholding + `15×3` horizontal morphological dilation in the lower 40% of the card to merge cursive signature strokes (`SIGNATURE`, `CRITICAL`). Automatically skipped for `aadhar` cards (which carry no handwritten signature) to eliminate false positives.
5. **EasyOCR + Digit Lookalike Normalization & Pattern Matching:**
   - Normalizes OCR character confusions inside 10-character PAN tokens (`O/o/Q→0`, `I/l→1`, `S→5`, `B→8`) via `OCRService.normalize_id_digits` without corrupting alphabetic prefixes.
   - Matches **Aadhaar** (`XXXX XXXX 1234`), **PAN** (`XXXXX1234X`), **EPIC Voter ID** (`XXX1234567`), **Driving Licence**, **Passport**, **DOB / bare dates** (`DD/MM/YYYY`), and **Name fields**.
   - **Data Minimization in Logs/DB:** `OCRService.mask_sensitive_text` redacts raw ID digits (`XXXX XXXX 1234`, `XXXXX1234X`, `XXX1234567`) before persisting `ocr_text`.
6. **Manual Interactive Editing:** Users can draw custom bounding boxes (`CUSTOM_SENSITIVE`, `CRITICAL`) or delete regions on `ImageCanvas`, persisted via `PUT /api/analyze/{analysis_id}/rois`.

### 5.2 Quality Analysis & Declarative YAML Rule Engine

- **`QualityService` ([quality_service.py](../backend/app/services/quality_service.py)):**
  - Blur via Laplacian variance (`lap_var < 80.0` → blurry)
  - Glare via saturated pixels `% >= 250` (`glare_pct > 12.0%` → glare)
  - Resolution check (`< 300 × 200` px → low resolution)
  - Brightness (grayscale mean) & contrast (grayscale standard deviation)
- **5 Declarative YAML Files (`backend/app/rules/`):**
  - `ocr_rules.yaml`: thresholds + regex patterns + quality/OCR alert definitions (`IMG_BLUR_DETECTED`, `IMG_GLARE_DETECTED`, `IMG_LOW_RESOLUTION`, `OCR_EMPTY_OUTPUT`, `OCR_CONF_LOW`).
  - `region_rules.yaml`: 9 ROI type specs + `document_layout_expectations` per class (`DOC_MISSING_EXPECTED_ROIS`).
  - `privacy_rules.yaml`: Sensitivity definitions + 4 built-in policies (`minimal`, `standard`, `strict`, `all`) + `custom` UI mode:

| Policy ID | UI Label | Sensitivity Levels Encrypted | Use Case |
|---|---|---|---|
| `minimal` | Selected identifiers | `CRITICAL` only | Encrypts only portraits, government ID numbers, QR codes, signatures, manual boxes |
| `standard` | **Recommended** | `HIGH`, `CRITICAL` | Also encrypts full names and dates while leaving boilerplate card layout visible |
| `strict` | More private | `MEDIUM`, `HIGH`, `CRITICAL` | Leaves only `LOW` public background / institutional headers |
| `all` | Select all | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` | Encrypts every detected region inside the document (except card perimeter boundary) |
| `custom` | Choose areas myself | User-checked `ROI-*` IDs | Granular per-region selection |

- **`RiskService` ([risk_service.py](../backend/app/services/risk_service.py)):** Produces a `0–100` score mapped across 5 priority bands (`LOW` `0–19`, `GUARDED` `20–39`, `MEDIUM` `40–59`, `HIGH` `60–79`, `CRITICAL` `80–100`), applying weighted penalties for exposed regions/biometrics/blur/glare/signature failure, a **`-75%` mitigation factor** once all `HIGH`/`CRITICAL` ROIs are AES-256-GCM encrypted, and automated action plans from `action_policies.yaml`.

---

## 6. Application Features, API Reference, Database & Simulation Lab

### 6.1 Frontend Workspace Pages (`Project/frontend/src/pages/`)

1. **`OverviewPage.tsx`:** Workspace telemetry cards (`Images processed`, `Sensitive areas found`, `Images restored`) + 3-step workflow summary.
2. **`AnalyzeImagePage.tsx` ("Protect image"):** Upload (`JPG/PNG/BMP/WebP`) or run built-in demo cards; interactive `ImageCanvas` supporting zoom and **Draw box** / delete ROI editing; sensitivity badges and quality/risk status; `Download original` button.
3. **`EncryptProtectPage.tsx` ("Choose what to protect"):** Select among 5 policies (`Recommended`, `More private`, `Selected identifiers`, `Select all`, `Choose areas myself`), optional **Argon2id passphrase lock**, visual shielded preview, `Download package (.isxp)`, `Download image`, Web Share API integration (`shareImage.ts`), and copyable `package_id`.
4. **`VerifyDecryptPage.tsx` ("Decrypt image"):** Supports **Upload `.isxp` file** (self-contained or paired with an external protected PNG to test tamper detection) OR **Package ID** lookup, plus optional passphrase & advanced custom X25519 private key PEM input. Displays a **5-point cryptographic verification strip** (`Dual signatures`, `Merkle block root`, `32×32 image blocks`, `AES-256-GCM ROIs`, `Lossless pixel hash`), interactive red 32×32 block overlay inspector showing `Expected` vs `Actual` SHA-256 hashes, and `Download decrypted image` / `Share image`.
5. **`HistoryAuditPage.tsx` ("Your files"):** Lists saved analyses, previews, status badges, ROI counts, quick jump to Decrypt, and permanent delete (removing files + cascade DB rows + `RECORD_DELETED` audit event).
6. **`SimulationLabPage.tsx` ("Simulation lab"):** Interactive sandbox running all **8 real-crypto scenarios** on synthetic 600×380 cards without touching Vault files. Features category filters, before/protected/after image comparisons, clickable 32×32 tamper grid on `SCN-06`, measured step-by-step execution log, and collapsible crypto proofs.

### 6.2 REST API Endpoints

| Router | Method & Path | Purpose |
|---|---|---|
| `routes_health` | `GET /api/health`, `GET /api/health/status` | System readiness, YOLO/CUDA/OCR status, public PEM keys, live `audit_chain` integrity verification |
| `routes_analysis` | `GET /api/analyze/samples`, `POST /api/analyze/sample/{name}`, `POST /api/analyze/upload`, `GET /api/analyze/{id}`, `PUT /api/analyze/{id}/rois` | Image ingestion + EXIF strip, YOLO+OCR+CV ROI pipeline, manual ROI persistence |
| `routes_crypto` | `POST /api/crypto/encrypt`, `GET /api/crypto/package/{id}`, `GET /api/crypto/download/{id}` | Selective AES-GCM + X25519/Argon2id + dual-signature packaging & `.isxp` download |
| `routes_reconstruction` | `POST /api/reconstruct`, `POST /api/reconstruct/upload` | Package/upload verification, tamper localization, DEK unwrap & lossless restoration |
| `routes_simulation` | `GET /api/simulation/scenarios`, `POST /api/simulation/run/{scenario_id}` | List and execute `SCN-01`–`SCN-08` synthetic scenarios |
| `routes_history` | `GET /api/history/metrics`, `GET /api/history/analyses`, `DELETE /api/history/analysis/{id}` | Dashboard telemetry, file history, cascade purge |

### 6.3 SQLite Database Schema ([models.py](../backend/app/database/models.py))

- `analysis_records`: Image dimensions, paths, `document_class`, `privacy_risk_score`, `priority_band`, SHA-256 digests (`original`, `protected`, `reconstructed`), status.
- `roi_records`: Bounding box `(x1, y1, x2, y2)`, `roi_type`, `detection_method`, `confidence`, masked `ocr_text`, `privacy_level`, `is_encrypted`, `encryption_status`.
- `rule_findings`: Triggered rule ID, severity, evidence, explanation, recommended action.
- `protected_packages`: `key_mode`, `public_key_id`, `ephemeral_public_key_hex`, wrapped key envelope (`wrapped_key_hex`, `nonce_hex`, `tag_hex`), `signature_hex`, `block_size`, `total_blocks`, `encrypted_roi_count`.
- `verification_records`: Integrity flags, tampered block counts, `tamper_map_json`.
- `audit_events`: Hash-chained audit ledger (`prev_event_hash`, `event_hash`, timestamp, actor, redacted details).

### 6.4 Simulation Lab Scenarios ([simulation_service.py](../backend/app/services/simulation_service.py))

All 8 scenarios generate deterministic `600×380` synthetic identity cards (`SIMULATIONS_DIR/fixtures/`) and run real backend services without polluting user records:

| ID | Category | Title | Core Verification Outcome |
|---|---|---|---|
| `SCN-01` | Privacy & Encryption | Protect & Restore an Identity Card | Encrypts 4 sensitive ROIs (`AES-256-GCM + X25519`), dual-signs, decrypts, and proves `100%` bit-for-bit pixel match |
| `SCN-02` | Image Quality | Catch a Blurry Photo | Applies `29×29` Gaussian blur; Laplacian sharpness drops below `80.0`, triggering `IMG_BLUR_DETECTED` |
| `SCN-03` | Image Quality | Catch Flash Glare on Card | Injects white flash reflection; saturated pixel ratio exceeds `12%`, triggering `IMG_GLARE_DETECTED` |
| `SCN-04` | Image Quality | Detect Missing Card Regions | Synthesizes Aadhaar card without portrait or QR; triggers `DOC_MISSING_EXPECTED_ROIS` |
| `SCN-05` | Privacy & Encryption | Compare Protection Levels | Runs `minimal` (`1` ROI), `standard` (`3` ROIs), and `strict` (`4` ROIs) on identical 5-tier card |
| `SCN-06` | Tamper Detection | Pinpoint Edited Pixels on Protected Image | Injects `50×50` patch at `(200, 200)` onto `228` (`32×32`) blocks; isolates exact broken blocks & visual red grid |
| `SCN-07` | Tamper Detection | Block Corrupted Encrypted Data | Flips 1 byte in `ciphertext_hex`; AES-256-GCM rejects with `TAMPERED_ROI_PAYLOAD` before pixel release |
| `SCN-08` | Tamper Detection | Block a Forged Digital Signature | Zeroes 32 bytes in `signature_hex`; dual verification halts upfront with `INVALID_SIGNATURE` |

---

## 7. Automated Verification & LLM Quick-Reference Appendix

### 7.1 Latest Verified Test & Build Status

- **Backend Automated Tests (`pytest`):** **18 / 18 passed** (`test_crypto.py` [7 tests], `test_pipeline_reconstruction.py` [4 tests including JPG pixel-matrix lossless roundtrip, Argon2id passphrase lock, and external preview block tamper localization], `test_roi_and_rules.py` [4 tests], `test_tamper.py` [3 tests]). *(Note: `test_api_integration.py` uses FastAPI `TestClient`, which is excluded inside restricted sandboxes and verified instead via direct Python execution & live Uvicorn server testing.)*
- **Simulation Verification:** All **8** scenarios (`SCN-01`–`SCN-08`) executed end-to-end returning 4 `step_outputs` each, `verdict_passed = True`, and live HTTP `200 OK` image fetches via `/storage/simulations/...`.
- **Frontend Static Analysis & Build:** `oxlint` passed with **0 warnings and 0 errors**; `tsc -b && vite build` compiled cleanly into `frontend/dist/`.
- **Version Control Hygiene:** Pushed `67` curated files cleanly to `https://github.com/kmanivignesh/ImageShieldX` (`main`) with `.gitignore` blocking all keys (`*.key`, `*.pem`), local databases (`*.db`), encrypted `.isxp` packages, user uploads/previews, `sample_data/`, `__pycache__/`, and `node_modules/`.

### 7.2 LLM Quick-Reference Context Block (Machine-Readable Summary)

```yaml
project: ImageShieldX
repo_root: Project/
backend_entry: backend/app/main.py (FastAPI app; uvicorn backend.app.main:app --port 8000)
frontend_entry: frontend/src/App.tsx (React 19 + TS 6 + Tailwind v4 + Vite 8)
model:
  weights: models/best.pt (5449285 bytes; sha256 prefix fb9cdc55b88a0bfe)
  architecture: yolo26n (Ultralytics 8.4.183, imgsz=640, nc=5)
  classes: [aadhar, driver-license, pan, passport, voter]
  best_epoch: 79/99 (P=0.98226, R=0.92623, mAP50=0.96612, mAP50-95=0.90938)
  test_mAP50: 0.976 (44 held-out test images; BoxF1=0.95 @ conf=0.780)
cryptography:
  package_format: .isxp v2.0.0 JSON (self-contained with base64 protected preview)
  roi_cipher: AES-256-GCM (256-bit DEK, 96-bit nonce, 128-bit tag, canonical JSON AAD)
  padding: ISO/IEC 7816-4 fixed 4096-byte buckets (pad_iso7816_4 / unpad_iso7816_4)
  key_wrapping:
    - mode: x25519 (Ephemeral X25519 ECDH + HKDF-SHA256 + AES-256-GCM)
    - mode: passphrase (Argon2id mem=65536KiB, t=3, p=4 + AES-256-GCM)
  signatures: Dual ECDSA-SECP256R1(SHA-256) + Ed25519(RFC 8032) over canonical JSON
  tamper_detection: 32x32 px BGR block SHA-256 grid + domain-separated binary Merkle root
  lossless_check: canonical contiguous BGR pixel matrix SHA-256 (original_pixel_sha256)
  audit_log: SHA-256 hash-chained audit_events table from GENESIS with secret redaction
```
