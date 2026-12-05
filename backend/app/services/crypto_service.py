import os
import json
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import x25519, ec, ed25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidSignature
from backend.app.config import (
    RECIPIENT_PRIVATE_KEY_PATH,
    RECIPIENT_PUBLIC_KEY_PATH,
    ECDSA_SIGNING_KEY_PATH,
    ECDSA_VERIFY_KEY_PATH,
    ED25519_SIGNING_KEY_PATH,
    ED25519_VERIFY_KEY_PATH,
    KEYS_DIR
)

PAD_BUCKET_SIZE = 4096
ARGON2_MEMORY_COST_KIB = 65536
ARGON2_ITERATIONS = 3
ARGON2_LANES = 4


class CryptoService:
    def __init__(self):
        self.recipient_private_key = None
        self.recipient_public_key = None
        self.signer_private_key = None
        self.signer_public_key = None
        self.ed25519_private_key = None
        self.ed25519_public_key = None
        self.public_key_id = ""
        self.signer_key_id = ""
        self.ed25519_key_id = ""
        self._initialize_keys()

    @staticmethod
    def _key_fingerprint(public_key, prefix: str) -> str:
        spki_der = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return f"{prefix}-{hashlib.sha256(spki_der).hexdigest()[:12]}"

    def _initialize_keys(self):
        """
        Loads or generates persistent local cryptographic key pairs:
        1. X25519 for Ephemeral Key Agreement / Session Key Wrapping
        2. SECP256R1 (ECDSA) for Digital Signatures
        3. Ed25519 for Deterministic Dual Digital Signatures
        """
        KEYS_DIR.mkdir(parents=True, exist_ok=True)

        # 1. Recipient X25519 key pair
        if RECIPIENT_PRIVATE_KEY_PATH.exists() and RECIPIENT_PUBLIC_KEY_PATH.exists():
            with open(RECIPIENT_PRIVATE_KEY_PATH, "rb") as f:
                self.recipient_private_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(RECIPIENT_PUBLIC_KEY_PATH, "rb") as f:
                self.recipient_public_key = serialization.load_pem_public_key(f.read())
        else:
            self.recipient_private_key = x25519.X25519PrivateKey.generate()
            self.recipient_public_key = self.recipient_private_key.public_key()
            with open(RECIPIENT_PRIVATE_KEY_PATH, "wb") as f:
                f.write(self.recipient_private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            with open(RECIPIENT_PUBLIC_KEY_PATH, "wb") as f:
                f.write(self.recipient_public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                ))

        # 2. Signer ECDSA (SECP256R1) key pair
        if ECDSA_SIGNING_KEY_PATH.exists() and ECDSA_VERIFY_KEY_PATH.exists():
            with open(ECDSA_SIGNING_KEY_PATH, "rb") as f:
                self.signer_private_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(ECDSA_VERIFY_KEY_PATH, "rb") as f:
                self.signer_public_key = serialization.load_pem_public_key(f.read())
        else:
            self.signer_private_key = ec.generate_private_key(ec.SECP256R1())
            self.signer_public_key = self.signer_private_key.public_key()
            with open(ECDSA_SIGNING_KEY_PATH, "wb") as f:
                f.write(self.signer_private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            with open(ECDSA_VERIFY_KEY_PATH, "wb") as f:
                f.write(self.signer_public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                ))

        # 3. Signer Ed25519 key pair
        if ED25519_SIGNING_KEY_PATH.exists() and ED25519_VERIFY_KEY_PATH.exists():
            with open(ED25519_SIGNING_KEY_PATH, "rb") as f:
                self.ed25519_private_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(ED25519_VERIFY_KEY_PATH, "rb") as f:
                self.ed25519_public_key = serialization.load_pem_public_key(f.read())
        else:
            self.ed25519_private_key = ed25519.Ed25519PrivateKey.generate()
            self.ed25519_public_key = self.ed25519_private_key.public_key()
            with open(ED25519_SIGNING_KEY_PATH, "wb") as f:
                f.write(self.ed25519_private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            with open(ED25519_VERIFY_KEY_PATH, "wb") as f:
                f.write(self.ed25519_public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                ))

        self.public_key_id = self._key_fingerprint(self.recipient_public_key, "recip")
        self.signer_key_id = self._key_fingerprint(self.signer_public_key, "ecdsa")
        self.ed25519_key_id = self._key_fingerprint(self.ed25519_public_key, "ed25519")

    # ==========================================
    # 0. ISO/IEC 7816-4 FIXED-BUCKET PADDING
    # ==========================================
    @staticmethod
    def pad_iso7816_4(data: bytes, bucket_size: int = PAD_BUCKET_SIZE) -> bytes:
        """
        Pads binary payloads to a fixed bucket size using ISO/IEC 7816-4 (0x80 followed by 0x00s)
        to prevent ROI ciphertext lengths from leaking compressed pixel entropy.
        """
        if bucket_size <= 0:
            return data
        rem = (len(data) + 1) % bucket_size
        zero_pad_len = (bucket_size - rem) % bucket_size
        return data + b"\x80" + (b"\x00" * zero_pad_len)

    @staticmethod
    def unpad_iso7816_4(padded: bytes) -> bytes:
        """Removes unambiguous ISO/IEC 7816-4 padding."""
        if not padded:
            raise ValueError("Empty padded payload")
        idx = len(padded) - 1
        while idx >= 0 and padded[idx] == 0:
            idx -= 1
        if idx < 0 or padded[idx] != 0x80:
            raise ValueError("Invalid ISO/IEC 7816-4 padding marker")
        return padded[:idx]

    # ==========================================
    # 1. AES-256-GCM ROI ENCRYPTION
    # ==========================================
    @staticmethod
    def generate_dek() -> bytes:
        """Generates a cryptographically secure 256-bit (32-byte) AES key."""
        return os.urandom(32)

    @classmethod
    def encrypt_roi_bytes(cls, roi_bytes: bytes, dek: bytes, aad_dict: dict, padded: bool = True) -> dict:
        """
        Encrypts ROI pixel payload using AES-256-GCM with optional ISO/IEC 7816-4 bucket padding.
        Binds aad_dict as Authenticated Additional Data (AAD).
        Returns unique 96-bit nonce, ciphertext, and tag.
        """
        payload = cls.pad_iso7816_4(roi_bytes, PAD_BUCKET_SIZE) if padded else roi_bytes
        nonce = os.urandom(12)  # 96-bit standard AES-GCM nonce
        aad = json.dumps(aad_dict, sort_keys=True).encode("utf-8")
        aesgcm = AESGCM(dek)
        ciphertext_with_tag = aesgcm.encrypt(nonce, payload, aad)
        ciphertext = ciphertext_with_tag[:-16]
        tag = ciphertext_with_tag[-16:]

        return {
            "nonce_hex": nonce.hex(),
            "ciphertext_hex": ciphertext.hex(),
            "tag_hex": tag.hex(),
            "aad": aad_dict
        }

    @classmethod
    def decrypt_roi_bytes(
        cls,
        ciphertext_hex: str,
        nonce_hex: str,
        tag_hex: str,
        aad_dict: dict,
        dek: bytes,
        padded: bool = True
    ) -> bytes:
        """
        Decrypts ROI pixel payload using AES-256-GCM.
        Verifies AAD and authentication tag, then removes ISO/IEC 7816-4 padding if enabled.
        Raises InvalidTag if tampered.
        """
        nonce = bytes.fromhex(nonce_hex)
        ciphertext = bytes.fromhex(ciphertext_hex)
        tag = bytes.fromhex(tag_hex)
        aad = json.dumps(aad_dict, sort_keys=True).encode("utf-8")

        aesgcm = AESGCM(dek)
        combined = ciphertext + tag
        plaintext = aesgcm.decrypt(nonce, combined, aad)
        return cls.unpad_iso7816_4(plaintext) if padded else plaintext

    # ==========================================
    # 2. HYBRID KEY ENCAPSULATION (X25519 + HKDF-SHA256)
    # ==========================================
    def protect_session_key(self, dek: bytes, recipient_public_key_pem: str = None) -> dict:
        """
        Protects the 256-bit DEK using Ephemeral X25519 Key Agreement:
        1. Generate ephemeral X25519 private key
        2. Perform ECDH with recipient public key -> shared secret
        3. Derive 256-bit Key-Wrapping Key (KWK) via HKDF-SHA256
        4. Wrap DEK with KWK using AES-256-GCM
        """
        target_pub = self.recipient_public_key
        key_id = self.public_key_id
        if recipient_public_key_pem:
            target_pub = serialization.load_pem_public_key(recipient_public_key_pem.encode("utf-8"))
            if not isinstance(target_pub, x25519.X25519PublicKey):
                raise ValueError("Recipient public key must be an X25519 public key")
            key_id = self._key_fingerprint(target_pub, "recip")

        ephemeral_private = x25519.X25519PrivateKey.generate()
        ephemeral_public = ephemeral_private.public_key()
        shared_secret = ephemeral_private.exchange(target_pub)

        salt = os.urandom(16)
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            info=b"imageshieldx-v1-dek-wrapping"
        )
        wrapping_key = hkdf.derive(shared_secret)

        wrap_nonce = os.urandom(12)
        aesgcm_wrapper = AESGCM(wrapping_key)
        wrapped_with_tag = aesgcm_wrapper.encrypt(wrap_nonce, dek, b"imageshieldx-session-dek")

        ephemeral_pub_bytes = ephemeral_public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )

        return {
            "public_key_id": key_id,
            "ephemeral_public_key_hex": ephemeral_pub_bytes.hex(),
            "salt_hex": salt.hex(),
            "nonce_hex": wrap_nonce.hex(),
            "wrapped_key_hex": wrapped_with_tag[:-16].hex(),
            "tag_hex": wrapped_with_tag[-16:].hex()
        }

    def unwrap_session_key(self, key_envelope: dict, recipient_private_key_pem: str = None) -> bytes:
        """
        Recovers the 256-bit DEK using recipient private key:
        1. Parse ephemeral public key
        2. Perform ECDH -> shared secret
        3. Derive KWK via HKDF-SHA256
        4. Unwrap DEK using AES-256-GCM
        """
        priv_key = self.recipient_private_key
        if recipient_private_key_pem:
            priv_key = serialization.load_pem_private_key(
                recipient_private_key_pem.encode("utf-8"),
                password=None
            )

        ephemeral_pub_bytes = bytes.fromhex(key_envelope["ephemeral_public_key_hex"])
        ephemeral_pub = x25519.X25519PublicKey.from_public_bytes(ephemeral_pub_bytes)
        shared_secret = priv_key.exchange(ephemeral_pub)

        salt = bytes.fromhex(key_envelope["salt_hex"])
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            info=b"imageshieldx-v1-dek-wrapping"
        )
        wrapping_key = hkdf.derive(shared_secret)

        wrap_nonce = bytes.fromhex(key_envelope["nonce_hex"])
        wrapped_key = bytes.fromhex(key_envelope["wrapped_key_hex"])
        tag = bytes.fromhex(key_envelope["tag_hex"])

        aesgcm_wrapper = AESGCM(wrapping_key)
        return aesgcm_wrapper.decrypt(wrap_nonce, wrapped_key + tag, b"imageshieldx-session-dek")

    # ==========================================
    # 2B. ARGON2ID PASSPHRASE KEY WRAPPING
    # ==========================================
    @staticmethod
    def protect_session_key_with_passphrase(dek: bytes, passphrase: str) -> dict:
        """
        Derives a 256-bit key-wrapping key from a user passphrase using memory-hard Argon2id,
        then wraps the DEK with AES-256-GCM.
        """
        if not passphrase:
            raise ValueError("Passphrase cannot be empty")
        salt = os.urandom(16)
        kdf = Argon2id(
            salt=salt,
            length=32,
            iterations=ARGON2_ITERATIONS,
            lanes=ARGON2_LANES,
            memory_cost=ARGON2_MEMORY_COST_KIB,
            ad=b"imageshieldx-v2-passphrase"
        )
        wrapping_key = kdf.derive(passphrase.encode("utf-8"))
        wrap_nonce = os.urandom(12)
        aesgcm_wrapper = AESGCM(wrapping_key)
        wrapped_with_tag = aesgcm_wrapper.encrypt(wrap_nonce, dek, b"imageshieldx-passphrase-dek")

        return {
            "kdf": "Argon2id",
            "memory_cost_kib": ARGON2_MEMORY_COST_KIB,
            "iterations": ARGON2_ITERATIONS,
            "lanes": ARGON2_LANES,
            "salt_hex": salt.hex(),
            "nonce_hex": wrap_nonce.hex(),
            "wrapped_key_hex": wrapped_with_tag[:-16].hex(),
            "tag_hex": wrapped_with_tag[-16:].hex()
        }

    @staticmethod
    def unwrap_session_key_with_passphrase(passphrase_envelope: dict, passphrase: str) -> bytes:
        """
        Re-derives the Argon2id key-wrapping key from passphrase and unwraps the DEK.
        Raises InvalidTag on wrong passphrase.
        """
        if not passphrase:
            raise ValueError("Passphrase required")
        salt = bytes.fromhex(passphrase_envelope["salt_hex"])
        iterations = max(1, min(int(passphrase_envelope.get("iterations", ARGON2_ITERATIONS)), 10))
        lanes = max(1, min(int(passphrase_envelope.get("lanes", ARGON2_LANES)), 16))
        memory_cost = max(8192, min(int(passphrase_envelope.get("memory_cost_kib", ARGON2_MEMORY_COST_KIB)), 262144))

        kdf = Argon2id(
            salt=salt,
            length=32,
            iterations=iterations,
            lanes=lanes,
            memory_cost=memory_cost,
            ad=b"imageshieldx-v2-passphrase"
        )
        wrapping_key = kdf.derive(passphrase.encode("utf-8"))
        wrap_nonce = bytes.fromhex(passphrase_envelope["nonce_hex"])
        wrapped_key = bytes.fromhex(passphrase_envelope["wrapped_key_hex"])
        tag = bytes.fromhex(passphrase_envelope["tag_hex"])

        aesgcm_wrapper = AESGCM(wrapping_key)
        return aesgcm_wrapper.decrypt(wrap_nonce, wrapped_key + tag, b"imageshieldx-passphrase-dek")

    # ==========================================
    # 3. DUAL DIGITAL SIGNATURES (ECDSA + ED25519)
    # ==========================================
    @staticmethod
    def _canonical_json(manifest_dict: dict) -> bytes:
        return json.dumps(manifest_dict, sort_keys=True, separators=(',', ':')).encode("utf-8")

    def sign_manifest(self, manifest_dict: dict) -> str:
        """
        Signs canonical JSON serialization of package manifest using SECP256R1 ECDSA with SHA-256.
        Returns hex-encoded DER signature.
        """
        canonical_json = self._canonical_json(manifest_dict)
        signature = self.signer_private_key.sign(
            canonical_json,
            ec.ECDSA(hashes.SHA256())
        )
        return signature.hex()

    def verify_manifest_signature(self, manifest_dict: dict, signature_hex: str) -> bool:
        """
        Verifies ECDSA signature against canonical manifest JSON.
        Returns True if valid, False if altered or forged.
        """
        try:
            canonical_json = self._canonical_json(manifest_dict)
            signature_bytes = bytes.fromhex(signature_hex)
            self.signer_public_key.verify(
                signature_bytes,
                canonical_json,
                ec.ECDSA(hashes.SHA256())
            )
            return True
        except (InvalidSignature, Exception):
            return False

    def sign_manifest_ed25519(self, manifest_dict: dict) -> str:
        """Signs canonical JSON manifest deterministically using Ed25519 (RFC 8032)."""
        canonical_json = self._canonical_json(manifest_dict)
        return self.ed25519_private_key.sign(canonical_json).hex()

    def verify_manifest_ed25519(self, manifest_dict: dict, ed25519_signature_hex: str) -> bool:
        """Verifies Ed25519 signature against canonical manifest JSON."""
        try:
            canonical_json = self._canonical_json(manifest_dict)
            self.ed25519_public_key.verify(bytes.fromhex(ed25519_signature_hex), canonical_json)
            return True
        except (InvalidSignature, Exception):
            return False

    def verify_manifest_dual(
        self,
        manifest_dict: dict,
        ecdsa_signature_hex: str,
        ed25519_signature_hex: str = None
    ) -> bool:
        """
        Verifies ECDSA signature and, when present (v2.0+ packages), Ed25519 signature as well.
        """
        if not ecdsa_signature_hex or not self.verify_manifest_signature(manifest_dict, ecdsa_signature_hex):
            return False
        if ed25519_signature_hex:
            return self.verify_manifest_ed25519(manifest_dict, ed25519_signature_hex)
        return True

    # ==========================================
    # 4. SHA-256 INTEGRITY DIGESTS
    # ==========================================
    @staticmethod
    def sha256_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def sha256_file(filepath: str) -> str:
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    def get_public_keys_info(self) -> dict:
        """Returns recipient & signer public keys in PEM format for display and verification."""
        recip_pem = self.recipient_public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode("utf-8")

        signer_pem = self.signer_public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode("utf-8")

        ed25519_pem = self.ed25519_public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode("utf-8")

        return {
            "recipient_key_id": self.public_key_id,
            "recipient_public_key_pem": recip_pem,
            "signer_key_id": self.signer_key_id,
            "signer_public_key_pem": signer_pem,
            "ed25519_key_id": self.ed25519_key_id,
            "ed25519_public_key_pem": ed25519_pem,
            "algorithm_roi": "AES-256-GCM",
            "algorithm_padding": f"ISO-7816-4 ({PAD_BUCKET_SIZE}B buckets)",
            "algorithm_key_agreement": "X25519 + HKDF-SHA256",
            "algorithm_passphrase_kdf": "Argon2id (64 MiB)",
            "algorithm_signature": "Dual ECDSA-SECP256R1 + Ed25519",
            "algorithm_integrity": "SHA-256 + Merkle Tree"
        }


crypto_service = CryptoService()
