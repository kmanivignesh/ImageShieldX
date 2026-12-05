import numpy as np
import pytest
from backend.app.services.tamper_service import tamper_service

def test_block_hashes_generation():
    # 128x128 synthetic image
    img = np.zeros((128, 128, 3), dtype=np.uint8)
    blocks = tamper_service.compute_block_hashes(img, block_size=32)

    # 128 / 32 = 4 blocks in each dimension = 16 blocks total
    assert len(blocks) == 16
    for b in blocks:
        assert b["w"] == 32
        assert b["h"] == 32
        assert len(b["digest"]) == 64  # SHA-256 hex digest length

def test_tamper_localization():
    img = np.zeros((128, 128, 3), dtype=np.uint8)
    blocks = tamper_service.compute_block_hashes(img, block_size=32)

    # Verify clean image
    clean_res = tamper_service.verify_tampering(img, blocks)
    assert clean_res["is_integrity_valid"] is True
    assert clean_res["tampered_block_count"] == 0
    assert clean_res["tamper_percentage"] == 0.0

    # Inject tamper at (40, 40)
    tampered_img = tamper_service.simulate_image_tamper(img, target_x=40, target_y=40, size=20)
    tamper_res = tamper_service.verify_tampering(tampered_img, blocks)

    assert tamper_res["is_integrity_valid"] is False
    assert tamper_res["tampered_block_count"] >= 1
    assert tamper_res["tamper_percentage"] > 0.0

    # Check that tampered blocks list identifies the modified block
    tampered_blocks = [b for b in tamper_res["tamper_map"] if b["is_tampered"]]
    assert len(tampered_blocks) >= 1


def test_merkle_root_commitment():
    img = np.zeros((128, 128, 3), dtype=np.uint8)
    blocks = tamper_service.compute_block_hashes(img, block_size=32)
    root1 = tamper_service.compute_merkle_root(blocks)
    assert len(root1) == 64

    tampered_blocks = [dict(b) for b in blocks]
    tampered_blocks[3]["digest"] = "0" * 64
    root2 = tamper_service.compute_merkle_root(tampered_blocks)
    assert root1 != root2
