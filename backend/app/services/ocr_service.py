import re
import cv2
import numpy as np
import torch
import easyocr

class OCRService:
    def __init__(self):
        self.reader = None
        self.use_gpu = torch.cuda.is_available()
        self.init_reader()

    def init_reader(self):
        try:
            print(f"[OCRService] Initializing EasyOCR (GPU={self.use_gpu})...")
            self.reader = easyocr.Reader(['en'], gpu=self.use_gpu)
            print("[OCRService] EasyOCR initialized successfully!")
        except Exception as e:
            print(f"[OCRService] Error initializing EasyOCR: {e}")
            self.reader = None

    def is_ready(self) -> bool:
        return self.reader is not None

    def extract_text(self, image_bgr: np.ndarray) -> list:
        """
        Runs OCR on the given image.
        Returns a list of dicts:
        [{
            "text": str,
            "confidence": float,
            "bbox": [x1, y1, x2, y2],
            "masked_text": str
        }]
        """
        if not self.is_ready():
            return []

        try:
            # EasyOCR accepts BGR numpy arrays or RGB. EasyOCR handles RGB internally.
            rgb_img = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
            results = self.reader.readtext(rgb_img)

            ocr_items = []
            for item in results:
                bbox_points, text, conf = item
                text_clean = text.strip()
                if not text_clean:
                    continue

                # EasyOCR returns 4 points: [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                pts = np.array(bbox_points).astype(int)
                x1 = int(np.min(pts[:, 0]))
                y1 = int(np.min(pts[:, 1]))
                x2 = int(np.max(pts[:, 0]))
                y2 = int(np.max(pts[:, 1]))

                masked = self.mask_sensitive_text(text_clean)

                ocr_items.append({
                    "text": text_clean,
                    "confidence": round(float(conf), 3),
                    "bbox": [x1, y1, x2, y2],
                    "masked_text": masked
                })

            return ocr_items
        except Exception as e:
            print(f"[OCRService] OCR inference error: {e}")
            return []

    @staticmethod
    def normalize_id_digits(text: str) -> str:
        """
        Normalizes common OCR lookalikes (O->0, I/l->1, S->5, B->8) inside digit-heavy ID tokens
        without corrupting alphabetic prefixes.
        """
        # Handle PAN-like 10-char tokens: 5 letters + 4 digits + 1 letter
        def _fix_pan(match):
            prefix, mid, suffix = match.group(1), match.group(2), match.group(3)
            fixed_mid = mid.translate(str.maketrans({"O": "0", "o": "0", "Q": "0", "I": "1", "l": "1", "S": "5", "B": "8"}))
            return f"{prefix}{fixed_mid}{suffix}"

        text = re.sub(r'\b([A-Z]{5})([0-9OoQIlSB]{4})([A-Z])\b', _fix_pan, text)
        return text

    @staticmethod
    def mask_sensitive_text(text: str) -> str:
        """
        Applies redaction masking to sensitive strings (e.g. Aadhaar, PAN, Voter ID).
        """
        normalized = OCRService.normalize_id_digits(text)

        # Aadhaar: XXXX XXXX 1234
        aadhaar_pattern = r'(\b[2-9]\d{3}\s?\d{4}\s?)(\d{4}\b)'
        normalized = re.sub(aadhaar_pattern, r'XXXX XXXX \2', normalized)

        # PAN: XXXXX1234X
        pan_pattern = r'\b[A-Z]{5}([0-9]{4}[A-Z])\b'
        normalized = re.sub(pan_pattern, r'XXXXX\1', normalized)

        # Voter ID: XXX1234567
        voter_pattern = r'\b[A-Z]{3}([0-9]{7})\b'
        normalized = re.sub(voter_pattern, r'XXX\1', normalized)

        return normalized

ocr_service = OCRService()
