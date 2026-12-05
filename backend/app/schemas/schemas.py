from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class BBox(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int

class RoiItem(BaseModel):
    id: str
    roi_type: str
    bbox: BBox
    detection_method: str
    confidence: float
    ocr_text: Optional[str] = None
    privacy_level: str
    explanation: Optional[str] = None
    is_encrypted: bool = False
    encryption_status: str = "PLAINTEXT"

class UpdateRoisRequest(BaseModel):
    rois: List[RoiItem]

class RuleFindingItem(BaseModel):
    rule_id: str
    rule_name: str
    severity: str
    evidence: Optional[str] = None
    explanation: Optional[str] = None
    recommended_action: Optional[str] = None

class QualityMetrics(BaseModel):
    width: int
    height: int
    megapixels: float
    blur_score: float
    is_blurry: bool
    brightness: float
    contrast: float
    glare_pct: float
    is_glare_excessive: bool
    is_low_res: bool

class AnalysisResponse(BaseModel):
    analysis_id: str
    filename: str
    original_image_url: str
    protected_preview_url: Optional[str] = None
    reconstructed_image_url: Optional[str] = None
    width: int
    height: int
    document_class: str
    document_confidence: float
    inference_time_ms: float
    privacy_risk_score: float
    priority_band: str
    original_sha256: str
    protected_sha256: Optional[str] = None
    reconstructed_sha256: Optional[str] = None
    status: str
    quality: QualityMetrics
    rois: List[RoiItem]
    findings: List[RuleFindingItem]
    recommended_actions: List[Dict[str, Any]]
    is_simulated: bool = False

class EncryptRequest(BaseModel):
    analysis_id: str
    policy: str = "standard"  # strict, standard, minimal, custom
    custom_roi_ids: Optional[List[str]] = None
    block_size: int = 32
    passphrase: Optional[str] = None
    recipient_public_key_pem: Optional[str] = None

class EncryptResponse(BaseModel):
    package_id: str
    analysis_id: str
    protected_preview_url: str
    package_download_url: str
    original_sha256: str
    protected_sha256: str
    signature_hex: str
    ed25519_signature_hex: Optional[str] = None
    key_mode: str = "x25519"
    block_merkle_root: Optional[str] = None
    public_key_id: str
    ephemeral_public_key_hex: str
    wrapped_key_hex: str
    total_blocks: int
    encrypted_roi_count: int
    rois: List[RoiItem]
    status: str

class DecryptReconstructRequest(BaseModel):
    package_id: str
    recipient_private_key_pem: Optional[str] = None  # If not provided, uses server recipient key
    passphrase: Optional[str] = None

class DecryptReconstructResponse(BaseModel):
    package_id: str
    analysis_id: str
    reconstructed_image_url: Optional[str] = None
    original_sha256: str
    reconstructed_sha256: Optional[str] = None
    is_hash_match: bool
    decrypted_roi_count: int
    total_protected_rois: int
    tampered_block_count: int = 0
    total_blocks: int = 0
    tamper_percentage: float = 0.0
    tamper_map: List[Dict[str, Any]] = []
    image_width: int = 0
    image_height: int = 0
    status: str  # RECONSTRUCTED, BLOCKED, FAILED
    message: str

class SimulationScenario(BaseModel):
    id: str
    title: str
    category: str
    description: str
    expected_outcome: str
    steps: List[str]

class SystemStatusResponse(BaseModel):
    yolo_model_loaded: bool
    yolo_checkpoint_path: str
    yolo_classes: List[str]
    device: str
    cuda_available: bool
    easyocr_ready: bool
    key_pairs_ready: bool
    storage_healthy: bool
    active_analyses_count: int
    packages_count: int
