from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from backend.app.database.session import Base

class AnalysisRecord(Base):
    __tablename__ = "analysis_records"

    id = Column(String, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    original_image_path = Column(String, nullable=False)
    protected_preview_path = Column(String, nullable=True)
    reconstructed_image_path = Column(String, nullable=True)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    document_class = Column(String, default="unknown")
    document_confidence = Column(Float, default=0.0)
    privacy_risk_score = Column(Float, default=0.0)
    priority_band = Column(String, default="LOW")
    original_sha256 = Column(String, nullable=True)
    protected_sha256 = Column(String, nullable=True)
    reconstructed_sha256 = Column(String, nullable=True)
    status = Column(String, default="ANALYZED")
    is_simulated = Column(Boolean, default=False)
    simulation_scenario = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    rois = relationship("RoiRecord", back_populates="analysis", cascade="all, delete-orphan")
    findings = relationship("RuleFindingRecord", back_populates="analysis", cascade="all, delete-orphan")
    packages = relationship("ProtectedPackageRecord", back_populates="analysis", cascade="all, delete-orphan")

class RoiRecord(Base):
    __tablename__ = "roi_records"

    id = Column(String, primary_key=True, index=True)
    analysis_id = Column(String, ForeignKey("analysis_records.id"), nullable=False)
    roi_type = Column(String, nullable=False)
    bbox_x1 = Column(Integer, nullable=False)
    bbox_y1 = Column(Integer, nullable=False)
    bbox_x2 = Column(Integer, nullable=False)
    bbox_y2 = Column(Integer, nullable=False)
    detection_method = Column(String, nullable=False)
    confidence = Column(Float, default=1.0)
    ocr_text = Column(String, nullable=True)
    privacy_level = Column(String, default="LOW")
    explanation = Column(Text, nullable=True)
    is_encrypted = Column(Boolean, default=False)
    encryption_status = Column(String, default="PLAINTEXT")
    created_at = Column(DateTime, default=datetime.utcnow)

    analysis = relationship("AnalysisRecord", back_populates="rois")

class RuleFindingRecord(Base):
    __tablename__ = "rule_findings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String, ForeignKey("analysis_records.id"), nullable=False)
    rule_id = Column(String, nullable=False)
    rule_name = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    evidence = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    analysis = relationship("AnalysisRecord", back_populates="findings")

class ProtectedPackageRecord(Base):
    __tablename__ = "protected_packages"

    id = Column(String, primary_key=True, index=True)
    analysis_id = Column(String, ForeignKey("analysis_records.id"), nullable=False)
    package_file_path = Column(String, nullable=False)
    original_sha256 = Column(String, nullable=False)
    protected_sha256 = Column(String, nullable=False)
    signature_hex = Column(Text, nullable=False)
    key_mode = Column(String, default="x25519")
    public_key_id = Column(String, nullable=False)
    ephemeral_public_key_hex = Column(String, nullable=False)
    wrapped_key_hex = Column(Text, nullable=False)
    nonce_hex = Column(String, nullable=False)
    tag_hex = Column(String, nullable=False)
    block_size = Column(Integer, default=32)
    total_blocks = Column(Integer, default=0)
    encrypted_roi_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    analysis = relationship("AnalysisRecord", back_populates="packages")

class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    package_id = Column(String, nullable=False)
    analysis_id = Column(String, nullable=False)
    is_signature_valid = Column(Boolean, default=False)
    is_integrity_valid = Column(Boolean, default=False)
    is_authorized = Column(Boolean, default=False)
    is_reconstructed = Column(Boolean, default=False)
    tampered_block_count = Column(Integer, default=0)
    tamper_percentage = Column(Float, default=0.0)
    tamper_map_json = Column(Text, nullable=True)
    verification_status = Column(String, default="PENDING")
    message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class AuditEventRecord(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String, nullable=True)
    package_id = Column(String, nullable=True)
    event_type = Column(String, nullable=False)
    severity = Column(String, default="INFO")
    actor = Column(String, default="SYSTEM")
    description = Column(Text, nullable=False)
    details_json = Column(Text, nullable=True)
    prev_event_hash = Column(String, nullable=True)
    event_hash = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
