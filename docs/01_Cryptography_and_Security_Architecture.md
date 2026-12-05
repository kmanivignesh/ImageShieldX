# Document 1 — Cryptographic Architecture, Protocols & Security Verification Reference

**Project:** ImageShieldX (`v2.0.0` Cryptographic Packaging Specification)  
**Primary Source Modules:**
- [`crypto_service.py`](../backend/app/services/crypto_service.py)
- [`packaging_service.py`](../backend/app/services/packaging_service.py)
- [`reconstruction_service.py`](../backend/app/services/reconstruction_service.py)
- [`tamper_service.py`](../backend/app/services/tamper_service.py)
- [`audit_service.py`](../backend/app/services/audit_service.py)

---

## 1. Design Goals & Security Invariants

ImageShieldX protects identity card images under an **untrusted storage & untrusted transport** threat model while preserving visual utility on non-sensitive document regions. Every cryptographic design choice enforces six strict invariants:

1. **Selective Confidentiality (ROI-Level AEAD):** Only policy-selected Regions of Interest (`FACE_PORTRAIT`, `ID_NUMBER`, `QR_CODE`, `SIGNATURE`, `NAME_FIELD`, `DATE_FIELD`, `CUSTOM_SENSITIVE`, etc.) are extracted and encrypted. Non-sensitive context remains plaintext in the shareable preview PNG.
2. **Traffic-Analysis & Entropy Length Hiding:** Encrypted ROI payloads are normalized to fixed `4096`-byte buckets (`ISO/IEC 7816-4`) prior to `AES-256-GCM` encryption so ciphertext sizes do not leak compressed PNG entropy or portrait complexity.
3. **Dual Access-Control Modes:** The per-package 256-bit Data Encryption Key (`DEK`) is encapsulated either asymmetrically via **Ephemeral X25519 ECDH + HKDF-SHA256** or password-locked via memory-hard **Argon2id**. Neither mode falls back silently to the other.
4. **Fail-Closed Dual Non-Repudiation:** Package authenticity is protected by **two independent signature schemes** (**ECDSA SECP256R1 with SHA-256** and **Ed25519 / RFC 8032**) over canonical deterministic JSON. Both are checked *before* any key unwrapping, Merkle verification, or image decoding occurs.
5. **Localized External Visual Tamper Detection:** Modifying any region of the shareable protected preview image breaks one or more blocks in a **32×32 pixel SHA-256 grid** committed via a **domain-separated SHA-256 binary Merkle tree**. Tampering is pinpointed to exact pixel coordinates without exposing any plaintext from encrypted ROIs.
6. **Zero-Knowledge Auditability & Bit-Exact Restoration:** Restored images verify canonical BGR matrix identity (`original_pixel_sha256`), guaranteeing mathematically bit-for-bit restoration even when uploaded originally as lossy `.jpg` or `.webp`. All security events enter an append-only, secret-redacting **SHA-256 hash chain** from `"GENESIS"`.

---

## 2. Cryptographic Key Hierarchy & Lifecycle

On startup, `CryptoService._initialize_keys()` checks `storage/keys/` and loads existing PEM keys or generates cryptographically random PKCS#8 private / SPKI public pairs (`cryptography.hazmat`).

| Key Pair | Curve / Primitive | Storage Paths (`storage/keys/`) | Fingerprint Formula (`_key_fingerprint`) | Role in System |
|---|---|---|---|---|
| **Recipient Key Agreement** | **X25519** (Curve25519 ECDH, RFC 7748) | `recipient_x25519_private.key` / `recipient_x25519_public.key` | `recip-` + `SHA256(DER_SPKI)[:12]` | Default local unwrapping recipient; can be overridden per-package with any recipient X25519 PEM |
| **Signer Key #1 (NIST EC)** | **ECDSA SECP256R1** (P-256, SHA-256) | `signer_ecdsa_private.key` / `signer_ecdsa_public.key` | `ecdsa-` + `SHA256(DER_SPKI)[:12]` | Primary DER-encoded manifest signature (`signature_hex`) |
| **Signer Key #2 (Edwards)** | **Ed25519** (Curve25519 EdDSA, RFC 8032) | `signer_ed25519_private.key` / `signer_ed25519_public.key` | `ed25519-` + `SHA256(DER_SPKI)[:12]` | Deterministic secondary 64-byte signature (`ed25519_signature_hex`) |
| **Ephemeral Sender Key** | **X25519** (1-time per package) | Ephemeral in memory; public raw 32B stored in manifest | `ephemeral_public_key_hex` (`64` hex chars) | Establishes unique ECDH shared secret per package |
| **Session Data Encryption Key** | **256-bit Symmetric Key** (`os.urandom(32)`) | Ephemeral in memory; never persisted unencrypted | Encrypted inside `key_envelope` or `passphrase_envelope` | Encrypts all selected ROI payloads inside one package |

```mermaid
flowchart TB
    CSPRNG["OS CSPRNG: os.urandom(32)"] --> DEK["256-bit Ephemeral DEK"]
    DEK --> AES["AES-256-GCM (ROI Cipher)"]
    
    subgraph ModeA["Mode A: Asymmetric Key Agreement"]
        Eph["Ephemeral X25519 sk_e"] --> ECDH["X25519(sk_e, pk_recipient)"]
        Recip["Recipient X25519 pk_recipient"] --> ECDH
        ECDH -->|"32B shared secret"| HKDF["HKDF-SHA256 (16B random salt, info='imageshieldx-v1-dek-wrapping')"]
        HKDF -->|"256-bit KWK"| WrapA["AES-256-GCM Wrap (aad='imageshieldx-session-dek')"]
    end

    subgraph ModeB["Mode B: Passphrase Lock"]
        Pass["User UTF-8 Passphrase"] --> Argon["Argon2id (m=65536 KiB, t=3, p=4, 16B salt, ad='imageshieldx-v2-passphrase')"]
        Argon -->|"256-bit KWK"| WrapB["AES-256-GCM Wrap (aad='imageshieldx-passphrase-dek')"]
    end

    DEK --> WrapA
    DEK --> WrapB
```

> [!IMPORTANT]
> When Mode B (`passphrase`) is enabled during packaging (`PackagingService.create_protected_package`), `key_envelope` is explicitly set to `None` (`public_key_id = "argon2id-passphrase"`). Therefore, even someone possessing the host server's `recipient_x25519_private.key` **cannot** decrypt a passphrase-locked package.

---

## 3. Authenticated ROI Encryption & Bucket Padding

### 3.1 Lossless Crop Encoding & Spatial Mask Isolation

For each detected ROI whose `privacy_level` satisfies the active policy (`minimal`, `standard`, `strict`, `all`, or `custom`) and whose `roi_type != "DOCUMENT_BOUNDARY"`:

1. Pixel slice extraction strictly inside `[by1:by2, bx1:bx2]` from OpenCV `img_bgr` (uint8, 3-channel BGR):
   ```python
   roi_pixels = img_bgr[by1:by2, bx1:bx2]
   success, png_bytes = cv2.imencode('.png', roi_pixels)
   ```
   Using `.png` guarantees lossless pixel preservation regardless of whether the user uploaded a `.jpg`, `.webp`, `.bmp`, or `.png` document.
2. **Spatial Isolation of the Visual Shield (`_render_shield_mask`):**
   - Only `img[y1:y2, x1:x2]` is overwritten with solid sage tint `(230, 240, 233)`, border `(85, 107, 82)`, and a short label (`[SHIELDED <TYPE>]`).
   - Pixels outside `[y1:y2, x1:x2]` are **never touched**, guaranteeing that stitching the decrypted `roi_pixels` back into `[by1:by2, bx1:bx2]` recovers every outer and inner pixel identically.

### 3.2 ISO/IEC 7816-4 Fixed-Bucket Padding (`PAD_BUCKET_SIZE = 4096`)

Before encrypting `png_bytes`, `CryptoService.pad_iso7816_4` appends `0x80` followed by zero or more `0x00` bytes so total length is an exact multiple of `4096` bytes:

$$\text{zero\_pad\_len} = (4096 - ((|M| + 1) \bmod 4096)) \bmod 4096$$
$$P = M \,\|\, \text{0x80} \,\|\, \text{0x00}^{\text{zero\_pad\_len}}$$

- **Why this matters cryptographically:** Because AES-GCM preserves plaintext length ($|C| = |P|$), unpadded AES-GCM reveals the PNG-compressed size of every biometric portrait and text block. Bucketing to `4096`-byte increments hides subtle entropy differences across ID numbers, portraits, and names.
- **Unambiguous Reversal (`unpad_iso7816_4`):** Scans backward from the end of decrypted plaintext skipping `0x00` bytes until encountering `0x80`. Even if original PNG bytes end in `0x80` or `0x00`, the appended mandatory `0x80` marker makes unpadding bijective (unit-tested with `b""`, `b"\x80"`, `b"\x00\x80\x00"`, `b"A"*4095`, `b"B"*4096`).

### 3.3 AES-256-GCM AEAD Construction & Canonical AAD Binding

Each ROI uses an independent **96-bit nonce** (`os.urandom(12)`) under the session's 256-bit `DEK`, producing ciphertext + a **128-bit GHASH authentication tag**:

- **Canonical AAD Dict:**
  ```json
  {
    "bbox": [bx1, by1, bx2, by2],
    "height": by2 - by1,
    "package_id": "PKG-...",
    "pad_bucket": 4096,
    "roi_id": "ROI-01",
    "roi_type": "FACE_PORTRAIT",
    "width": bx2 - bx1
  }
  ```
- **Serialization:** `aad = json.dumps(aad_dict, sort_keys=True).encode("utf-8")`.
- **Security Property:** Because `package_id`, `roi_id`, `roi_type`, coordinates, and `pad_bucket` are authenticated inside GCM GHASH alongside ciphertext, cut-and-paste attacks (moving ciphertext between packages or swapping two ROIs inside one package) are mathematically impossible without knowing `DEK`.

---

## 4. Key Wrapping Specifications

### 4.1 Ephemeral X25519 + HKDF-SHA256 (Mode A)

1. Load recipient public key `pk_R` (default server X25519 key or caller-supplied PEM).
2. Generate ephemeral X25519 pair `(sk_e, pk_e)`.
3. Compute ECDH shared secret: $Z = \text{X25519}(sk_e, pk_R)$ (32 bytes).
4. Derive 256-bit `KWK` using `HKDF`:
   - Hash: `SHA-256`, Length: `32` bytes
   - Salt: `os.urandom(16)` (fresh 128-bit salt per package)
   - Info: `b"imageshieldx-v1-dek-wrapping"`
5. Wrap `DEK` via `AES-256-GCM(KWK, wrap_nonce=12B, ad=b"imageshieldx-session-dek")`.
6. Discard `sk_e`, `Z`, and `KWK` from memory; store `{public_key_id, ephemeral_public_key_hex, salt_hex, nonce_hex, wrapped_key_hex, tag_hex}`.

### 4.2 Argon2id Passphrase Wrapping (Mode B) & DoS Clamping

1. Generate `16`-byte random salt (`os.urandom(16)`).
2. Derive 256-bit `KWK` via `Argon2id`:
   - `memory_cost = 65536` KiB (`64` MiB)
   - `iterations = 3` (`time_cost = 3`)
   - `lanes = 4` (`parallelism = 4`)
   - Associated Data (`ad`): `b"imageshieldx-v2-passphrase"`
3. Wrap `DEK` via `AES-256-GCM(KWK, wrap_nonce=12B, ad=b"imageshieldx-passphrase-dek")`.
4. **Verifier Resource-Exhaustion Defense (`unwrap_session_key_with_passphrase`):**
   Before running `Argon2id` on an untrusted `.isxp` file, the backend clamps declared cost parameters:
   - `iterations = clamp(int(...), 1, 10)`
   - `lanes = clamp(int(...), 1, 16)`
   - `memory_cost = clamp(int(...), 8192, 262144)` (max 256 MiB)
   preventing a maliciously edited JSON manifest from allocating gigabytes of RAM or hanging the server during unlock.

---

## 5. Dual Digital Signatures & Canonical Manifest Signing

### 5.1 Deterministic JSON Canonicalization

Python dictionaries are canonicalized via:
```python
canonical_json = json.dumps(manifest_dict, sort_keys=True, separators=(',', ':')).encode("utf-8")
```
Removing whitespace ambiguity and enforcing key sorting guarantees byte-for-byte identical signing/verification across Python runs and external verifiers.

### 5.2 What Is Signed vs. Excluded

- **Included in signed `manifest`:**
  `package_id`, `analysis_id`, `version` (`"2.0.0"`), `policy`, `key_mode`, `original_sha256`, `original_pixel_sha256`, `protected_sha256`, `image_dimensions`, `block_size`, `total_blocks`, `block_merkle_root`, `block_hashes`, `key_envelope`, `passphrase_envelope`, `encrypted_rois`, `public_key_id`, `signer_key_id`, `ed25519_key_id`.
- **Populated *after* signing (excluded when verifying):**
  `signature_hex` (ECDSA DER hex), `ed25519_signature_hex` (Ed25519 128-hex-char string), and `protected_preview_b64` (base64 PNG preview embedded so `.isxp` is portable — independently checked against the *signed* `protected_sha256` digest!).

### 5.3 Algorithm Agility & Hybrid Assurance

Requiring both **ECDSA SECP256R1** (`ec.ECDSA(hashes.SHA256())`) and **Ed25519** (`ed25519.Ed25519PrivateKey.sign()`) via `CryptoService.verify_manifest_dual()` provides dual-curve assurance: an attacker must compromise two distinct elliptic curves (`NIST P-256` and `Curve25519`) to forge a v2.0.0 manifest. For backwards compatibility with v1 packages lacking `ed25519_signature_hex`, ECDSA remains mandatory (`if not ecdsa_signature_hex: return False`).

---

## 6. Spatial Tamper Localization & Domain-Separated Merkle Tree

### 6.1 32×32 Block Grid Hashing (`TamperService.compute_block_hashes`)

The protected preview image `H × W` (BGR uint8) is partitioned in row-major order into `32×32` blocks (edge blocks clipped cleanly to `min(32, h - y)` by `min(32, w - x)`). Each block stores:
$$\text{digest}_{x,y} = \text{SHA-256}(\text{contiguous\_bytes}(\text{img}[y:y+h_b, x:x+w_b]))$$

### 6.2 Domain-Separated Binary Merkle Tree (`TamperService.compute_merkle_root`)

To prevent **second-preimage leaf/node confusion attacks** (RFC 6962 / Certificate Transparency style):
- **Leaf Node Hash (`0x00` domain prefix):**
  $$L_i = \text{SHA-256}(\text{0x00} \,\|\, \text{UTF8}(f\text{"}\{x\}:\{y\}:\{w\}:\{h\}:\{\text{digest}\}\text{"}))$$
- **Internal Node Hash (`0x01` domain prefix):**
  If a tree level has odd length, the final node is duplicated (`level.append(level[-1])`), then pairs are combined as:
  $$N_{j} = \text{SHA-256}(\text{0x01} \,\|\, C_{2j} \,\|\, C_{2j+1})$$
- **Empty Tree:** Returns `SHA-256(b"")`.
- Any mutation to a single block coordinate, dimension, or block digest alters the root digest (`test_merkle_root_commitment`).

### 6.3 How External Image Tamper Localization Works

When a user verifies an `.isxp` package together with an external protected preview PNG (`POST /api/reconstruct/upload` with `protected_image` attached):
1. Both dual signatures and `block_merkle_root` verify the reference `block_hashes` stored inside `.isxp`.
2. `tamper_service.verify_tampering(reconstructed_img, manifest["block_hashes"])` rehashes every `32×32` block in the uploaded PNG.
3. If an area outside `block_hashes`'s boundary was cropped (`ry + rh > h or rx + rw > w`), the block is tagged `actual_hash = "DIMENSION_MISMATCH"`.
4. Otherwise, blocks where `actual_hash != expected_hash` increment `tampered_block_count`, compute `tamper_percentage`, and return `tamper_map` to the UI — rendering interactive red boxes right over the exact modified pixels with `Expected` vs `Actual` SHA-256 hashes.
5. **Crucial Separation of Integrity Layers:** Because encrypted ROI ciphertexts live *inside* the signed `.isxp` manifest (not inside the PNG pixel buffer), tampering with unencrypted background areas of the PNG *still* flags `tampered_block_count > 0` and localizes the altered pixels, while encrypted ROIs remain 100% protected by AES-256-GCM inside `.isxp`! Conversely, corrupting `encrypted_rois` ciphertext fails AES-256-GCM directly (`TAMPERED_ROI_PAYLOAD`).

---

## 7. Complete `.isxp` v2.0.0 Package Format Specification

```json
{
  "package_id": "PKG-3B9421D60D5D",
  "analysis_id": "ANL-A1B2C3D4",
  "version": "2.0.0",
  "policy": "standard",
  "key_mode": "x25519",
  "original_sha256": "<64-hex raw uploaded file digest>",
  "original_pixel_sha256": "<64-hex contiguous BGR matrix digest>",
  "protected_sha256": "<64-hex protected preview PNG digest>",
  "image_dimensions": { "width": 600, "height": 380 },
  "block_size": 32,
  "total_blocks": 228,
  "block_merkle_root": "<64-hex Merkle root over 228 blocks>",
  "block_hashes": [
    { "x": 0, "y": 0, "w": 32, "h": 32, "digest": "<64-hex>" }
  ],
  "key_envelope": {
    "public_key_id": "recip-<12-hex>",
    "ephemeral_public_key_hex": "<64-hex X25519 pubkey>",
    "salt_hex": "<32-hex 16B salt>",
    "nonce_hex": "<24-hex 12B nonce>",
    "wrapped_key_hex": "<64-hex 32B wrapped DEK>",
    "tag_hex": "<32-hex 16B GCM tag>"
  },
  "passphrase_envelope": null,
  "encrypted_rois": [
    {
      "roi_id": "ROI-01",
      "roi_type": "FACE_PORTRAIT",
      "bbox": { "x1": 35, "y1": 90, "x2": 165, "y2": 250 },
      "aad": {
        "bbox": [35, 90, 165, 250],
        "height": 160,
        "package_id": "PKG-3B9421D60D5D",
        "pad_bucket": 4096,
        "roi_id": "ROI-01",
        "roi_type": "FACE_PORTRAIT",
        "width": 130
      },
      "nonce_hex": "<24-hex>",
      "ciphertext_hex": "<multiple of 4096*2 hex chars>",
      "tag_hex": "<32-hex>"
    }
  ],
  "public_key_id": "recip-<12-hex>",
  "signer_key_id": "ecdsa-<12-hex>",
  "ed25519_key_id": "ed25519-<12-hex>",
  "signature_hex": "<DER ECDSA signature hex>",
  "ed25519_signature_hex": "<128-hex 64B Ed25519 signature>",
  "protected_preview_b64": "<base64 PNG bytes verified against protected_sha256>"
}
```

---

## 8. Cryptographic Audit Ledger ([audit_service.py](../backend/app/services/audit_service.py))

Every event stored in SQLite table `audit_events` forms an unbroken chronological hash chain:
- **Genesis anchor:** First chained event sets `prev_event_hash = "GENESIS"`.
- **Canonical link hash:** `SHA-256(json.dumps({prev_event_hash, event_type, severity, actor, analysis_id, package_id, description, details_json, created_at}, sort_keys=True, separators=(",", ":")))` (timestamps normalized to UTC naive `microsecond=0` ISO-8601).
- **Mandatory Redaction:** Before serialization, any key matching `private`, `secret`, `password`, or `passphrase` is replaced with `"[REDACTED_SECURITY_PARAMETER]"`.
- **Continuous Verification:** `GET /api/health/status` runs `audit_service.verify_chain()` and returns `{"valid": true|false, "checked_events": N, "broken_id": id|null}`.
