export interface BBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface RoiItem {
  id: string;
  roi_type: string;
  bbox: BBox;
  detection_method: string;
  confidence: number;
  ocr_text?: string | null;
  privacy_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  explanation?: string | null;
  is_encrypted: boolean;
  encryption_status: 'PLAINTEXT' | 'ENCRYPTED' | 'DECRYPTED' | 'FAILED';
}

export interface RuleFindingItem {
  rule_id: string;
  rule_name: string;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  evidence?: string | null;
  explanation?: string | null;
  recommended_action?: string | null;
}

export interface QualityMetrics {
  width: number;
  height: number;
  megapixels: number;
  blur_score: number;
  is_blurry: boolean;
  brightness: number;
  contrast: number;
  glare_pct: number;
  is_glare_excessive: boolean;
  is_low_res: boolean;
}

export interface RecommendedAction {
  id: string;
  name: string;
  description: string;
  automated: boolean;
}

export interface AnalysisResponse {
  analysis_id: string;
  package_id?: string | null;
  filename: string;
  original_image_url: string;
  protected_preview_url?: string | null;
  reconstructed_image_url?: string | null;
  width: number;
  height: number;
  document_class: string;
  document_confidence: number;
  inference_time_ms: number;
  privacy_risk_score: number;
  priority_band: 'LOW' | 'GUARDED' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  original_sha256: string;
  protected_sha256?: string | null;
  reconstructed_sha256?: string | null;
  status: string;
  quality: QualityMetrics;
  rois: RoiItem[];
  findings: RuleFindingItem[];
  recommended_actions: RecommendedAction[];
  is_simulated?: boolean;
}

export interface EncryptResponse {
  package_id: string;
  analysis_id: string;
  protected_preview_url: string;
  package_download_url: string;
  original_sha256: string;
  protected_sha256: string;
  signature_hex: string;
  ed25519_signature_hex?: string | null;
  key_mode?: string;
  block_merkle_root?: string | null;
  public_key_id: string;
  ephemeral_public_key_hex: string;
  wrapped_key_hex: string;
  total_blocks: number;
  encrypted_roi_count: number;
  privacy_risk_score: number;
  priority_band: 'LOW' | 'GUARDED' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  rois: RoiItem[];
  status: string;
}

export interface TamperBlock {
  x: number;
  y: number;
  w: number;
  h: number;
  is_tampered: boolean;
  expected_hash: string;
  actual_hash: string;
}

export interface DecryptReconstructResponse {
  package_id: string;
  analysis_id: string;
  reconstructed_image_url?: string | null;
  original_sha256: string;
  reconstructed_sha256?: string | null;
  is_hash_match: boolean;
  decrypted_roi_count: number;
  total_protected_rois: number;
  tampered_block_count?: number;
  total_blocks?: number;
  tamper_percentage?: number;
  tamper_map?: TamperBlock[];
  image_width?: number;
  image_height?: number;
  status: string;
  message: string;
}

export interface SimulationScenario {
  id: string;
  title: string;
  category: string;
  description: string;
  expected_outcome: string;
  steps: string[];
}

export interface SimulationStepOutput {
  step: string;
  status?: string;
  message?: string;
  expected?: string;
  tampered_blocks?: number;
  tamper_pct?: number;
  is_hash_match?: boolean;
  decrypted_rois?: number;
}

export interface SimulationRunResult {
  scenario: SimulationScenario;
  is_simulated: boolean;
  disclaimer: string;
  results: {
    package_id: string;
    original_sha256: string;
    protected_sha256: string;
    signature_hex: string;
    block_merkle_root?: string;
    verdict_title?: string;
    verdict_passed?: boolean;
    plain_summary?: string;
    metrics?: Array<{ label: string; value: string }>;
    visuals?: {
      input_image_url?: string | null;
      input_label?: string | null;
      protected_image_url?: string | null;
      protected_label?: string | null;
      result_image_url?: string | null;
      result_label?: string | null;
      tamper_map?: TamperBlock[];
      image_width?: number;
      image_height?: number;
    };
    step_outputs: SimulationStepOutput[];
  };
}

export interface SystemStatus {
  yolo_model_loaded: boolean;
  yolo_checkpoint_path: string;
  yolo_classes: string[];
  device: string;
  cuda_available: boolean;
  easyocr_ready: boolean;
  key_pairs_ready: boolean;
  storage_healthy: boolean;
  active_analyses_count: number;
  packages_count: number;
  audit_chain?: {
    valid: boolean;
    checked_events: number;
    broken_id: number | null;
  };
  keys: {
    recipient_key_id: string;
    recipient_public_key_pem: string;
    signer_key_id: string;
    signer_public_key_pem: string;
    algorithm_roi: string;
    algorithm_key_agreement: string;
    algorithm_kdf: string;
    algorithm_signature: string;
    algorithm_integrity: string;
  };
}

export interface OverviewMetrics {
  total_images: number;
  total_rois: number;
  sensitive_rois: number;
  encrypted_rois: number;
  total_verifications: number;
  verified_clean: number;
  tampered_count: number;
  reconstructed_count: number;
  recent_events: Array<{
    id: number;
    event_type: string;
    severity: string;
    actor: string;
    description: string;
    created_at: string;
  }>;
}

export interface AnalysisHistoryItem {
  id: string;
  package_id: string | null;
  filename: string;
  document_class: string;
  document_confidence: number;
  privacy_risk_score: number;
  priority_band: string;
  status: string;
  roi_count: number;
  created_at: string;
  original_image_url: string | null;
  protected_preview_url: string | null;
  reconstructed_image_url: string | null;
}

export interface SampleCard {
  filename: string;
  doc_type: string;
  path: string;
}
