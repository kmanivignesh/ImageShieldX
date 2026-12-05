import os
from pathlib import Path
import torch

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
UPLOADS_DIR = STORAGE_DIR / "uploads"
PREVIEWS_DIR = STORAGE_DIR / "previews"
PACKAGES_DIR = STORAGE_DIR / "packages"
REPORTS_DIR = STORAGE_DIR / "reports"
KEYS_DIR = STORAGE_DIR / "keys"
SIMULATIONS_DIR = STORAGE_DIR / "simulations"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
RULES_DIR = Path(__file__).resolve().parent / "rules"

# Ensure all storage directories exist
for p in [STORAGE_DIR, UPLOADS_DIR, PREVIEWS_DIR, PACKAGES_DIR, REPORTS_DIR, KEYS_DIR, SIMULATIONS_DIR, SAMPLE_DATA_DIR]:
    p.mkdir(parents=True, exist_ok=True)

# Database
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{STORAGE_DIR / 'imageshieldx.db'}")

# Model configuration
PRIMARY_MODEL_PATH = BASE_DIR / "best.pt"
SECONDARY_MODEL_PATH = BASE_DIR / "models" / "best.pt"
MODEL_PATH = str(PRIMARY_MODEL_PATH if PRIMARY_MODEL_PATH.exists() else SECONDARY_MODEL_PATH)

# Device configuration (CUDA if available, else CPU)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Security and Cryptography
RECIPIENT_PRIVATE_KEY_PATH = KEYS_DIR / "recipient_x25519_private.key"
RECIPIENT_PUBLIC_KEY_PATH = KEYS_DIR / "recipient_x25519_public.key"
ECDSA_SIGNING_KEY_PATH = KEYS_DIR / "signer_ecdsa_private.key"
ECDSA_VERIFY_KEY_PATH = KEYS_DIR / "signer_ecdsa_public.key"
ED25519_SIGNING_KEY_PATH = KEYS_DIR / "signer_ed25519_private.key"
ED25519_VERIFY_KEY_PATH = KEYS_DIR / "signer_ed25519_public.key"

DEFAULT_BLOCK_SIZE = 32
DEFAULT_CONF_THRESHOLD = 0.25
DEFAULT_INFERENCE_SIZE = 640
