import os
import pytest
from backend.app.services.crypto_service import crypto_service
from cryptography.exceptions import InvalidTag

def test_aes_gcm_roundtrip():
    dek = crypto_service.generate_dek()
    assert len(dek) == 32

    payload = b"TopSecretCitizenBiometricPayload_12345"
    aad = {"roi_id": "ROI-01", "roi_type": "FACE_PORTRAIT"}

    enc = crypto_service.encrypt_roi_bytes(payload, dek, aad)
    assert "ciphertext_hex" in enc
    assert "nonce_hex" in enc
    assert "tag_hex" in enc
    assert len(bytes.fromhex(enc["nonce_hex"])) == 12

    decrypted = crypto_service.decrypt_roi_bytes(
        enc["ciphertext_hex"],
        enc["nonce_hex"],
        enc["tag_hex"],
        aad,
        dek
    )
    assert decrypted == payload

def test_aes_gcm_tamper_detection():
    dek = crypto_service.generate_dek()
    payload = b"ConfidentialGovernmentIDNumber"
    aad = {"roi_id": "ROI-02", "roi_type": "ID_NUMBER"}

    enc = crypto_service.encrypt_roi_bytes(payload, dek, aad)

    # Corrupt 1 byte of ciphertext
    ct = enc["ciphertext_hex"]
    corrupted_ct = ("00" if ct[:2] != "00" else "FF") + ct[2:]

    with pytest.raises(InvalidTag):
        crypto_service.decrypt_roi_bytes(
            corrupted_ct,
            enc["nonce_hex"],
            enc["tag_hex"],
            aad,
            dek
        )

def test_session_key_wrapping_x25519():
    dek = crypto_service.generate_dek()

    # Wrap DEK via Ephemeral X25519 ECDH + HKDF-SHA256
    envelope = crypto_service.protect_session_key(dek)
    assert "ephemeral_public_key_hex" in envelope
    assert "wrapped_key_hex" in envelope
    assert "salt_hex" in envelope

    # Unwrap with recipient private key
    recovered_dek = crypto_service.unwrap_session_key(envelope)
    assert recovered_dek == dek

def test_ecdsa_signature_verification():
    manifest = {
        "package_id": "PKG-TEST-01",
        "original_sha256": "abcdef1234567890",
        "policy": "standard"
    }

    sig_hex = crypto_service.sign_manifest(manifest)
    assert len(sig_hex) > 60

    # Verification must pass on untampered manifest
    assert crypto_service.verify_manifest_signature(manifest, sig_hex) is True

    # Verification must fail on tampered manifest
    tampered_manifest = dict(manifest)
    tampered_manifest["policy"] = "strict"
    assert crypto_service.verify_manifest_signature(tampered_manifest, sig_hex) is False


def test_iso7816_padding_and_edge_bytes():
    for sample in [b"", b"\x80", b"\x00\x80\x00", b"A" * 4095, b"B" * 4096]:
        padded = crypto_service.pad_iso7816_4(sample, bucket_size=4096)
        assert len(padded) % 4096 == 0
        assert crypto_service.unpad_iso7816_4(padded) == sample


def test_argon2id_passphrase_wrapping():
    dek = crypto_service.generate_dek()
    env = crypto_service.protect_session_key_with_passphrase(dek, "correct-horse-battery")
    assert env["kdf"] == "Argon2id"
    assert crypto_service.unwrap_session_key_with_passphrase(env, "correct-horse-battery") == dek

    with pytest.raises(InvalidTag):
        crypto_service.unwrap_session_key_with_passphrase(env, "wrong-passphrase")


def test_dual_ecdsa_and_ed25519_signatures():
    manifest = {"package_id": "PKG-DUAL-01", "version": "2.0.0"}
    ecdsa_sig = crypto_service.sign_manifest(manifest)
    ed_sig = crypto_service.sign_manifest_ed25519(manifest)
    assert len(bytes.fromhex(ed_sig)) == 64

    assert crypto_service.verify_manifest_dual(manifest, ecdsa_sig, ed_sig) is True
    bad_ed = ("00" if ed_sig[:2] != "00" else "ff") + ed_sig[2:]
    assert crypto_service.verify_manifest_dual(manifest, ecdsa_sig, bad_ed) is False
