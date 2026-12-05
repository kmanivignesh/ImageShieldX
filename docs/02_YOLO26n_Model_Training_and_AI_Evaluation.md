# Document 2 — AI / YOLO26n Model Training, Datasets, Evaluation & Multi-Modal CV Pipeline

**Training Artifacts Directory:** `identify_ImageShieldX_YOLO26_Results/ImageShieldX_YOLO26_Results/`  
**Deployed Weights File:** [`models/best.pt`](../models/best.pt) (`5,449,285` bytes, SHA-256 prefix `fb9cdc55b88a0bfe`)  
**Runtime AI Modules:** [`model_service.py`](../backend/app/services/model_service.py), [`ocr_service.py`](../backend/app/services/ocr_service.py), [`roi_service.py`](../backend/app/services/roi_service.py), [`quality_service.py`](../backend/app/services/quality_service.py)

---

## 1. Datasets, Inspection & Preparation Pipeline

All training preparation was conducted locally using reproducible Jupyter notebooks and Python audit scripts before uploading to Kaggle GPU for YOLO26n training.

### 1.1 Dataset 1 — Identity Card Document Detector (Used to Train Production `best.pt`)

- **Preparation Notebook:** ImageShieldX_Local_IdentityCard_Preprocessing.ipynb
- **Source Dataset:** `identity-card-classifier.v1i.yolo26/` (Roboflow `aanish-jxkbd / identity-card-classifier-v6uqh`, v1, CC BY 4.0)
  - Original raw folders: `train` (`120` images) and `valid` (`100` images); no `test` split existed on disk (`220` images total, `0` missing labels, `0` unreadable images, `0` corrupt annotations).
  - Class imbalance ratio (max/min): `62 / 19 = 3.263`.
- **Stratified Split Output:** `identity-card-classifier.v1i.yolo26_prepared_60_20_20/data.yaml`
  - Split algorithm: `seeded-greedy-multilabel` (`RANDOM_SEED = 42`; fallback because `iterative-stratification` was absent) targeting a strict **60% / 20% / 20%** stratified partition:

| Class ID | Class Name | Overall Count | Train (`131` imgs / `59.55%`) | Valid (`45` imgs / `20.45%`) | Test (`44` imgs / `20.00%`) |
|---:|---|---:|---:|---:|---:|
| `0` | `aadhar` | 42 | 25 | 8 | 9 |
| `1` | `driver-license` | 59 | 35 | 12 | 12 |
| `2` | `pan` | 38 | 23 | 8 | 7 |
| `3` | `passport` | 19 | 11 | 4 | 4 |
| `4` | `voter` | 62 | 37 | 13 | 12 |
| **Total** | **5 Classes** | **220** | **131** | **45** | **44** |

![Training split label instance distribution and bounding box geometry](./graphs/train_labels.jpg)

### 1.2 Dataset 2 — Secondary Multi-Document KYC Corpus (Prepared Only)

- **Inspection & Preparation Files:**
  - inspect_kyc_dataset.py
  - ImageShieldX_KYC_Dataset_Inspection.ipynb
  - ImageShieldX_Prepare_KYC_for_YOLO26.ipynb
- **Source Dataset:** `KYC DOCUMENTS.v1i.yolo26/` (Roboflow `abc-4rfex / kyc-documents`, v1, CC BY 4.0) — **7,273 images** (stretched `640 × 640`, no synthetic Roboflow augmentations):
  - `train`: `5,092` images, `valid`: `1,454` images, `test`: `727` images (`0` missing/orphan label files).
- **Polygon-to-BBox Normalization Finding:**
  - Strict validation flagged **`66` polygon segmentation label rows** (`11–19` floats per row: `train: 49`, `valid: 10`, `test: 7`) alongside `7,208` standard 5-value YOLO detection rows (`class xc yc w h`).
  - `ImageShieldX_Prepare_KYC_for_YOLO26.ipynb` computed enclosing axis-aligned bounding boxes `(xmin, ymin, xmax, ymax) → (xc, yc, w, h)` for every polygon row, outputting `KYC DOCUMENTS.v1i.yolo26_prepared_detection/` with **`7,273` validated images**, **`7,274` detection bounding boxes**, and **`0` rejected rows** (`0: PaySlip = 525`, `1: bankstatement = 3,977`, `2: drivinglicense = 583`, `3: voterid = 2,189`).
  - *Scope note:* Only the 5-class `identity_card_yolo26n` model was trained and deployed (`models/best.pt`).

---

## 2. Model Architecture & Kaggle Training Hyperparameters

Logged verbatim in `identity_card_yolo26n/args.yaml` and `best.pt` checkpoint metadata (`2026-10-20T17:13:52+00:00`, Ultralytics `8.4.183`, Kaggle `device: '0'`):

| Category | Exact Parameter Values |
|---|---|
| **Base Checkpoint & Head** | `yolo26n.pt` (`yolo26n.yaml`, `scale: 'n'`, `task: detect`, `end2end: True`, `reg_max: 1`, `nc: 5`, `pretrained: True`) |
| **Input & Loader** | `imgsz: 640`, `batch: 16`, `workers: 2`, `rect: False`, `cache: False`, `amp: True` (Automatic Mixed Precision), `seed: 42`, `deterministic: True` |
| **Schedule & Early Stop** | `epochs: 100`, `patience: 20`, `save_period: 10` → Best epoch **79** + patience `20` triggered early stop at **Epoch 99** (`257.97 s` total training wall-clock time; `208.94 s` to best checkpoint) |
| **Optimizer & LR Schedule** | Configured `optimizer: auto` (`lr0: 0.01`) → Resolved to **`AdamW`**, `lr0: 0.001111` (`lr/pg0` peaked at `0.001078` at epoch 4, annealed monotonically to `3.31078e-05` at epoch 99), `lrf: 0.01`, `weight_decay: 0.0005`, `warmup_epochs: 3.0`, `cos_lr: False`, `nbs: 64` |
| **Loss Function Weights** | `box: 7.5`, `cls: 0.5`, `dfl: 1.5`, `dis: 6.0` |
| **Augmentation Policy** | `mosaic: 1.0`, `close_mosaic: 10` (mosaic turned off for epochs 91–99), `erasing: 0.4`, `fliplr: 0.5`, `scale: 0.5`, `translate: 0.1`, `hsv_h: 0.015`, `hsv_s: 0.7`, `hsv_v: 0.4`, `auto_augment: randaugment`; `degrees: 0.0`, `shear: 0.0`, `perspective: 0.0`, `flipud: 0.0`, `mixup: 0.0` |
| **Inference Thresholds** | Validation/eval `iou: 0.7`, `max_det: 300`; Runtime backend `DEFAULT_CONF_THRESHOLD = 0.25`, `DEFAULT_INFERENCE_SIZE = 640` |

> *Note: Sample ID card detection thumbnail omitted from repository docs to avoid publishing identity document PII.*

---

## 3. Training Convergence & Loss Trajectory (Epochs 1–99)

Extracted from `identity_card_yolo26n/results.csv` (byte-identical to `training_metrics_copy.csv`):

| Epoch | Time (s) | Train Box | Train Cls | Train L1 | Val Box | Val Cls | Precision `P(B)` | Recall `R(B)` | `mAP@50(B)` | `mAP@50-95(B)` | LR (`pg0`) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 46.14 | 0.9191 | 17.4562 | 0.0227 | 0.6649 | 34.3187 | 0.6225 | 0.0500 | 0.0534 | 0.0275 | 0.000329 |
| 10 | 67.86 | 0.9302 | 2.3244 | 0.0269 | 0.8646 | 3.2591 | 0.7583 | 0.5993 | 0.7448 | 0.5569 | 0.001012 |
| 20 | 88.75 | 0.5875 | 0.8313 | 0.0140 | 0.8952 | 1.0672 | 0.8928 | 0.8686 | 0.9415 | 0.7683 | 0.000902 |
| 30 | 109.34 | 0.5697 | 0.7000 | 0.0131 | 0.7226 | 0.5963 | 0.9197 | **0.9647** | 0.9696 | 0.8502 | 0.000792 |
| 38 | 125.65 | 0.5070 | 0.5019 | 0.0117 | 0.7707 | 0.5054 | 0.9207 | 0.9430 | **0.9750** | 0.8424 | 0.000704 |
| 50 | 149.90 | 0.4520 | 0.4002 | 0.0097 | 0.5943 | 0.5045 | 0.9811 | 0.9110 | 0.9583 | 0.8728 | 0.000572 |
| 53 | 155.94 | 0.4322 | 0.4166 | 0.0095 | 0.6820 | 0.4327 | **0.9859** | 0.9216 | 0.9630 | 0.8430 | 0.000539 |
| 70 | 190.65 | 0.3527 | 0.3309 | 0.0082 | 0.5942 | 0.3288 | 0.9697 | 0.9200 | 0.9624 | 0.8832 | 0.000352 |
| **79 (Best)** | **208.94** | **0.3278** | **0.2386** | **0.0073** | **0.5642** | **0.3566** | **0.9823** | **0.9262** | **0.9661** | **0.9094** | 0.000253 |
| 90 | 231.65 | 0.3145 | 0.3434 | 0.0071 | 0.5573 | 0.3345 | 0.9856 | 0.9212 | 0.9587 | 0.8887 | 0.000132 |
| 91 (`close_mosaic`) | 241.05 | 0.3774 | 0.3891 | 0.0132 | 0.5639 | 0.3740 | 0.9853 | 0.9244 | 0.9545 | 0.8849 | 0.000121 |
| 99 (Stop) | 257.97 | 0.3809 | 0.2588 | 0.0141 | 0.5469 | 0.3476 | 0.9738 | 0.9346 | 0.9563 | 0.8869 | 0.000033 |

![Complete loss, precision, recall, and mAP curves across 99 training epochs](./graphs/train_results.png)

### Key Learning Dynamics
- Rapid initial convergence occurred during epochs `1–12` (`mAP@50` climbed from `0.053` to `0.943`).
- `mAP@50-95` (strict IoU localization quality across `0.50:0.95`) steadily climbed from `0.768` (epoch 20) to its peak **`0.90938`** at **epoch 79** (`P = 0.98226`, `R = 0.92623`, `mAP@50 = 0.96612`).
- At epoch 91, disabling mosaic (`close_mosaic: 10`) fine-tuned un-mosaiced full-frame geometry for the last 9 epochs, with no overfitting divergence in validation losses (`val/box_loss` settled cleanly at `0.5469`).

---

## 4. Validation, Held-Out Test & Real-World Evaluation Results

### 4.1 Validation vs. Test Split Curve Evaluations (`best.pt`)

| Metric / Class `AP@0.5` | End-of-Run (`identity_card_yolo26n`) | Validation Best Checkpoint (45 imgs) | Held-Out Test Best Checkpoint (44 imgs) |
|---|---:|---:|---:|
| **`all` classes `mAP@0.5`** | **`0.966`** | **`0.970`** | **`0.976`** |
| `aadhar` | `0.995` | `0.995` | `0.995` |
| `driver-license` | `0.856` | `0.873` | `0.995` |
| `pan` | `0.995` | `0.995` | `0.995` |
| `passport` | `0.995` | `0.995` | `0.945` |
| `voter` | `0.990` | `0.990` | `0.952` |
| **Peak Box F1 @ Conf** | `0.95` @ `0.771` | `0.95` @ `0.810` | `0.95` @ `0.780` |
| **Max Box Precision / Recall** | `1.00` / `0.98` | `1.00` / `0.98` | `1.00` / `0.99` |

````carousel
![Validation split PR curve showing 0.970 mAP@0.5 across all 5 classes](./graphs/val_BoxPR_curve.png)
<!-- slide -->
![Validation split F1-confidence curve peaking at 0.95 at conf 0.810](./graphs/val_BoxF1_curve.png)
<!-- slide -->
![Held-out test split PR curve achieving 0.976 mAP@0.5](./graphs/test_BoxPR_curve.png)
<!-- slide -->
![Held-out test F1-confidence curve peaking at 0.95 at conf 0.780](./graphs/test_BoxF1_curve.png)
<!-- slide -->
![Validation normalized confusion matrix](./graphs/val_confusion_matrix_normalized.png)
<!-- slide -->
![Held-out test normalized confusion matrix](./graphs/test_confusion_matrix_normalized.png)
````

#### Understanding Confusion Matrix Values vs. PR/F1 Curves
- Ultralytics computes confusion matrices at a single fixed low default confidence threshold, where many overlapping background candidate boxes fall into the `background` false-positive column (e.g., `79–99` low-score proposals).
- Across thresholds (`BoxF1_curve.png`), precision-recall trade-off stays remarkably sharp: **F1 reaches `0.95` on train, validation, and held-out test (`0.771–0.810`)**, and held-out test achieves **`0.976 mAP@0.5`**.
- In production (`ModelService.predict_document`), ImageShieldX runs with `conf = 0.25` and keeps the **highest-confidence card class prediction** (`highest_conf`), completely immune to lower-scoring secondary boxes.

### 4.2 Real-World Inference Results (`real_world_data/results/detection_results.csv`)

Run via `real_world_data/test_model.py` (`CONFIDENCE_THRESHOLD = 0.25`, `IMAGE_SIZE = 640`) across 9 unseen real-world test photographs (**100% card detection success**, `14` boxes logged):

| Test Image | Detected Class ID / Name | Confidence | Bounding Box `(x1, y1, x2, y2)` |
|---|---|---:|---|
| `test_image1.jpeg` | `0: aadhar` (primary) + `aadhar`, `driver-license`, `aadhar` | **0.94338**, 0.93691, 0.84938, 0.69566 | `(21.61, 203.17, 239.65, 341.54)` ... |
| `test_image2.jpeg` | `0: aadhar` (primary) + `driver-license` | **0.86842**, 0.36973 | `(1.64, 2.61, 261.69, 208.8)` |
| `test_image3.jpeg` | `2: pan` (primary) + `pan` | **0.74805**, 0.67406 | `(0.0, 0.0, 707.9, 404.09)` |
| `test_image4.jpeg` | `0: aadhar` | **0.92947** | `(37.69, 0.0, 540.22, 369.0)` |
| `test_image5.jpeg` | `1: driver-license` | **0.36774** | `(39.1, 0.0, 547.0, 365.0)` |
| `test_image6.jpeg` | `0: aadhar` | **0.86375** | `(79.66, 366.41, 303.59, 511.38)` |
| `test_image7.jpeg` | `1: driver-license` | **0.70675** | `(77.12, 14.28, 677.53, 400.43)` |
| `test_image_8.jpeg` | `1: driver-license` | **0.93124** | `(0.0, 0.0, 704.79, 408.05)` |
| `test_image9.jpeg` | `1: driver-license` | **0.64260** | `(59.52, 59.49, 459.71, 329.24)` |

````carousel
> *Note: Sample ID card detection thumbnail omitted from repository docs to avoid publishing identity document PII.*
<!-- slide -->
> *Note: Sample ID card detection thumbnail omitted from repository docs to avoid publishing identity document PII.*
<!-- slide -->
> *Note: Sample ID card detection thumbnail omitted from repository docs to avoid publishing identity document PII.*
````

---

## 5. Multi-Modal ROI Extraction & Post-YOLO Pipeline

Because `YOLO26n` localizes *document boundaries & card types* rather than every sub-field (`ID_NUMBER`, `FACE_PORTRAIT`, `QR_CODE`, `SIGNATURE`, `DATE_FIELD`), `ROIService` + `OCRService` combine **five complementary detectors**:

1. **YOLO Document Boundary (`yolo_detector`):** Sets `DOCUMENT_BOUNDARY` (`LOW` sensitivity) and predicts `document_class` (`aadhar`, `pan`, `driver-license`, `passport`, `voter`), driving layout expectation checks (`region_rules.yaml`) and card-specific heuristics.
2. **Histogram-Equalized Haar Face Portrait (`haar_cascade` / `layout_prior`):**
   - Runs `cv2.equalizeHist(gray)` + `haarcascade_frontalface_default.xml` (`scaleFactor=1.1`, `minNeighbors=4`, `minSize=8%`), padding boxes by `+14%` so hair and chin stay inside encrypted bounds.
   - Falls back to structural card priors (`layout_prior`, `conf=0.75`) when poor lighting defeats Haar detection.
3. **2D QR Code Detector (`opencv_qr_detector`):** Captures biometric Aadhaar/credential QR patches > `20×20` px (`QR_CODE`, `CRITICAL`).
4. **Signature Connected-Component Stroke Cluster (`connected_component`):**
   - Scans lower 40% (`0.6*h : h`) using `adaptiveThreshold` + horizontal `15×3` morphological dilation (`cv2.dilate`), filtering compact contours (`0.12w < cw < 0.55w`, `0.03h < ch < 0.22h`, `1.5 < aspect < 6.0`, `area > 0.5%`).
   - Disabled specifically when `document_class == "aadhar"` so Aadhaar bottom banners/slogans never falsely trigger `SIGNATURE`.
5. **EasyOCR + Lookalike Digit Repair + Sensitive Redaction (`ocr_pattern_match` / `ocr_field`):**
   - Repairs `O/o/Q → 0`, `I/l → 1`, `S → 5`, `B → 8` strictly inside positions `[5..8]` of PAN tokens (`[A-Z]{5}[0-9OoQIlSB]{4}[A-Z]`).
   - Matches Aadhaar (`XXXX XXXX 1234`), PAN (`XXXXX1234X`), EPIC Voter (`XXX1234567`), DL, Passport, labeled/bare dates (`DATE_FIELD`, `HIGH`), and names (`NAME_FIELD`, `HIGH`).
   - Masks sensitive ID digits before DB persistence or JSON return (`mask_sensitive_text`).

---

## 6. All Training & Evaluation Artifact Paths

Base results directory: `R = <local-yolo-results-dir>`

| Category | Exact Paths |
|---|---|
| **Metrics & Configs** | `R\training_metrics_copy.csv`, `R\identity_card_yolo26n\results.csv`, `R\identity_card_yolo26n\args.yaml` |
| **Weights** | `R\identity_card_yolo26n\weights\best.pt`, `R\real_world_data\identify_documents_best.pt`, `Project\models\best.pt` |
| **Training Plots** | `R\identity_card_yolo26n\results.png`, `labels.jpg`, `BoxPR_curve.png`, `BoxF1_curve.png`, `BoxP_curve.png`, `BoxR_curve.png`, `confusion_matrix.png`, `confusion_matrix_normalized.png`, `train_batch0..2/810..812.jpg`, `val_batch0..1_{labels,pred}.jpg` |
| **Validation Plots** | `R\validation_best_checkpoint\BoxPR_curve.png`, `BoxF1_curve.png`, `BoxP_curve.png`, `BoxR_curve.png`, `confusion_matrix.png`, `confusion_matrix_normalized.png`, `val_batch0..2_{labels,pred}.jpg` |
| **Held-Out Test Plots** | `R\test_best_checkpoint\BoxPR_curve.png`, `BoxF1_curve.png`, `BoxP_curve.png`, `BoxR_curve.png`, `confusion_matrix.png`, `confusion_matrix_normalized.png`, `val_batch0..2_{labels,pred}.jpg` |
| **Real-World Suite** | `R\real_world_data\test_model.py`, `R\real_world_data\results\detection_results.csv`, `R\real_world_data\results\test_image*_detected.jpg` |
