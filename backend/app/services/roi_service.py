import re
import cv2
import numpy as np
from backend.app.services.ocr_service import ocr_service

class ROIService:
    def __init__(self):
        # Load OpenCV Haar cascade for face detection
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        self.qr_detector = cv2.QRCodeDetector()

    def detect_rois(self, image_bgr: np.ndarray, doc_detection: dict, ocr_items: list) -> list:
        """
        Synthesizes multiple detection modalities:
        1. YOLO document boundary
        2. OpenCV Haar Face/Portrait detector
        3. OpenCV QR Code & Barcode detector
        4. OpenCV Signature contour detector
        5. OCR-based sensitive text fields (ID numbers, names, dates)
        """
        img_h, img_w = image_bgr.shape[:2]
        rois = []
        roi_counter = 1

        # 1. Document boundary from YOLO
        if doc_detection and doc_detection.get("detected") and doc_detection.get("bbox"):
            bx1, by1, bx2, by2 = self._clip_bbox(doc_detection["bbox"], img_w, img_h)
            rois.append({
                "id": f"ROI-{roi_counter:02d}",
                "roi_type": "DOCUMENT_BOUNDARY",
                "bbox": {"x1": bx1, "y1": by1, "x2": bx2, "y2": by2},
                "detection_method": "yolo_detector",
                "confidence": doc_detection["confidence"],
                "ocr_text": doc_detection["document_class"].upper(),
                "privacy_level": "LOW",
                "explanation": f"Document boundary detected by YOLO model for {doc_detection['document_class']}.",
                "is_encrypted": False,
                "encryption_status": "PLAINTEXT"
            })
            roi_counter += 1

        # 2. Face / Biometric Portrait detection
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        # Apply histogram equalization to assist face detection in uneven lighting
        eq_gray = cv2.equalizeHist(gray)
        faces = self.face_cascade.detectMultiScale(
            eq_gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(int(img_w * 0.08), int(img_h * 0.08))
        )

        for (fx, fy, fw, fh) in faces:
            # Add padding around face so hair/chin aren't clipped
            pad_w = int(fw * 0.14)
            pad_h = int(fh * 0.14)
            fbx1, fby1, fbx2, fby2 = self._clip_bbox(
                [fx - pad_w, fy - pad_h, fx + fw + pad_w, fy + fh + pad_h], img_w, img_h
            )
            rois.append({
                "id": f"ROI-{roi_counter:02d}",
                "roi_type": "FACE_PORTRAIT",
                "bbox": {"x1": fbx1, "y1": fby1, "x2": fbx2, "y2": fby2},
                "detection_method": "haar_cascade",
                "confidence": 0.92,
                "ocr_text": None,
                "privacy_level": "CRITICAL",
                "explanation": "Biometric face portrait identified. Highly sensitive personal identifiable information.",
                "is_encrypted": False,
                "encryption_status": "PLAINTEXT"
            })
            roi_counter += 1

        # If no face found via Haar in a document card, check standard document layout (e.g. left or right portrait zone)
        if len(faces) == 0 and doc_detection and doc_detection.get("detected"):
            # Typical ID portrait is either left 25% or right 25% in top 60%
            # If voter card or DL or passport, estimate portrait area as heuristic candidate
            doc_class = doc_detection.get("document_class", "")
            if doc_class in ["voter", "driver-license", "passport", "aadhar", "pan"]:
                pw = int(img_w * 0.28)
                ph = int(img_h * 0.38)
                px1 = int(img_w * 0.05) if doc_class in ["voter", "driver-license"] else int(img_w * 0.65)
                py1 = int(img_h * 0.15)
                fbx1, fby1, fbx2, fby2 = self._clip_bbox([px1, py1, px1 + pw, py1 + ph], img_w, img_h)
                rois.append({
                    "id": f"ROI-{roi_counter:02d}",
                    "roi_type": "FACE_PORTRAIT",
                    "bbox": {"x1": fbx1, "y1": fby1, "x2": fbx2, "y2": fby2},
                    "detection_method": "layout_prior",
                    "confidence": 0.75,
                    "ocr_text": None,
                    "privacy_level": "CRITICAL",
                    "explanation": f"Card layout structural prior indicates standard portrait location for {doc_class}.",
                    "is_encrypted": False,
                    "encryption_status": "PLAINTEXT"
                })
                roi_counter += 1

        # 3. QR Code & Barcode Detection
        retval, decoded_info, points, _ = self.qr_detector.detectAndDecodeMulti(image_bgr)
        if points is not None and len(points) > 0:
            for pts in points:
                pts = pts.astype(int)
                qx1 = int(np.min(pts[:, 0]))
                qy1 = int(np.min(pts[:, 1]))
                qx2 = int(np.max(pts[:, 0]))
                qy2 = int(np.max(pts[:, 1]))
                if (qx2 - qx1) > 20 and (qy2 - qy1) > 20:
                    bx1, by1, bx2, by2 = self._clip_bbox([qx1, qy1, qx2, qy2], img_w, img_h)
                    rois.append({
                        "id": f"ROI-{roi_counter:02d}",
                        "roi_type": "QR_CODE",
                        "bbox": {"x1": bx1, "y1": by1, "x2": bx2, "y2": by2},
                        "detection_method": "opencv_qr_detector",
                        "confidence": 0.95,
                        "ocr_text": "[ENCODED_BIOMETRIC_PAYLOAD]",
                        "privacy_level": "CRITICAL",
                        "explanation": "2D Machine-readable QR Code holding encoded cryptographic credentials and citizen data.",
                        "is_encrypted": False,
                        "encryption_status": "PLAINTEXT"
                    })
                    roi_counter += 1

        # 4. Signature Detection via Connected Component stroke density in bottom region
        # Skip for Aadhaar cards (which do not carry handwritten signatures)
        doc_class_lower = (doc_detection.get("document_class", "") if doc_detection else "").lower()
        sig_roi = None if doc_class_lower == "aadhar" else self._detect_signature_candidate(image_bgr)
        if sig_roi:
            bx1, by1, bx2, by2 = self._clip_bbox(sig_roi, img_w, img_h)
            rois.append({
                "id": f"ROI-{roi_counter:02d}",
                "roi_type": "SIGNATURE",
                "bbox": {"x1": bx1, "y1": by1, "x2": bx2, "y2": by2},
                "detection_method": "connected_component",
                "confidence": 0.82,
                "ocr_text": None,
                "privacy_level": "CRITICAL",
                "explanation": "Handwritten signature stroke cluster detected. Legally binding biometric marker.",
                "is_encrypted": False,
                "encryption_status": "PLAINTEXT"
            })
            roi_counter += 1

        # 5. Sensitive OCR Text Fields Pattern Matching
        id_patterns = [
            (r'\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b', 'ID_NUMBER', 'CRITICAL', 'Aadhaar 12-digit Government UID'),
            (r'\b[A-Z]{5}[0-9]{4}[A-Z]\b', 'ID_NUMBER', 'CRITICAL', 'Income Tax PAN alphanumeric identifier'),
            (r'\b[A-Z]{3}[0-9]{7}\b', 'ID_NUMBER', 'CRITICAL', 'Election Commission EPIC Voter ID'),
            (r'\b[A-Z]{2}[0-9]{2}\s?[0-9]{11}\b', 'ID_NUMBER', 'CRITICAL', 'State Driving Licence Number'),
            (r'\b[A-Z][0-9]{7,8}\b', 'ID_NUMBER', 'CRITICAL', 'Indian Passport Number'),
            (r'\b(DOB|Date of Birth|Birth)[:\s]*([0-3]?[0-9][/-][0-1]?[0-9][/-][1-2][0-9]{3})\b', 'DATE_FIELD', 'HIGH', 'Citizen Date of Birth'),
            (r'\b[0-3]?[0-9][/-][0-1]?[0-9][/-](?:19|20)[0-9]{2}\b', 'DATE_FIELD', 'HIGH', 'Document Date / Date of Birth'),
            (r'\b(Name|Father\'s Name|Guardian)[:\s]*([A-Z\s]{3,30})\b', 'NAME_FIELD', 'HIGH', 'Citizen Legal Full Name')
        ]

        for item in ocr_items:
            raw_text = item["text"]
            normalized_text = ocr_service.normalize_id_digits(raw_text)
            t_bbox = item["bbox"]
            matched_any = False

            for pattern, r_type, p_level, desc in id_patterns:
                m = re.search(pattern, normalized_text, re.IGNORECASE)
                if m:
                    pad = 6
                    bx1, by1, bx2, by2 = self._clip_bbox(
                        [t_bbox[0] - pad, t_bbox[1] - pad, t_bbox[2] + pad, t_bbox[3] + pad], img_w, img_h
                    )
                    rois.append({
                        "id": f"ROI-{roi_counter:02d}",
                        "roi_type": r_type,
                        "bbox": {"x1": bx1, "y1": by1, "x2": bx2, "y2": by2},
                        "detection_method": "ocr_pattern_match",
                        "confidence": item["confidence"],
                        "ocr_text": item["masked_text"],
                        "privacy_level": p_level,
                        "explanation": f"Detected {desc} with confidence {item['confidence']}.",
                        "is_encrypted": False,
                        "encryption_status": "PLAINTEXT"
                    })
                    roi_counter += 1
                    matched_any = True
                    break

            # If not a specific ID pattern, check if it's general document text block
            if not matched_any and len(raw_text) > 3:
                # Classify names or general text
                is_name_candidate = ("NAME" in raw_text.upper() or "KUMAR" in raw_text.upper() or "SINGH" in raw_text.upper())
                r_type = "NAME_FIELD" if is_name_candidate else "DOCUMENT_TEXT_BLOCK"
                p_level = "HIGH" if is_name_candidate else "LOW"

                bx1, by1, bx2, by2 = self._clip_bbox(t_bbox, img_w, img_h)
                rois.append({
                    "id": f"ROI-{roi_counter:02d}",
                    "roi_type": r_type,
                    "bbox": {"x1": bx1, "y1": by1, "x2": bx2, "y2": by2},
                    "detection_method": "ocr_field",
                    "confidence": item["confidence"],
                    "ocr_text": item["masked_text"],
                    "privacy_level": p_level,
                    "explanation": f"Document text block: '{item['masked_text'][:25]}...' ({p_level} sensitivity).",
                    "is_encrypted": False,
                    "encryption_status": "PLAINTEXT"
                })
                roi_counter += 1

        return rois

    def _detect_signature_candidate(self, image_bgr: np.ndarray) -> list:
        """
        Heuristic signature detector searching in lower 40% of document for
        interconnected cursive stroke contours with horizontal stroke merging and padding.
        """
        h, w = image_bgr.shape[:2]
        lower_y0 = int(h * 0.6)
        lower_region = image_bgr[lower_y0:h, :]
        gray_lower = cv2.cvtColor(lower_region, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray_lower, (3, 3), 0)
        thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 4)

        # Merge horizontally adjacent cursive strokes so multi-part signatures aren't clipped
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
        merged = cv2.dilate(thresh, kernel, iterations=1)

        contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        best_box = None
        max_area = 0

        for c in contours:
            x, y, cw, ch = cv2.boundingRect(c)
            area = cw * ch
            aspect_ratio = cw / float(ch + 1e-5)
            # Signatures are compact clusters (not full-width card border/banner lines)
            if (
                w * 0.12 < cw < w * 0.55
                and h * 0.03 < ch < h * 0.22
                and 1.5 < aspect_ratio < 6.0
                and area > (w * h * 0.005)
            ):
                if area > max_area:
                    max_area = area
                    pad_x = max(6, int(cw * 0.10))
                    pad_y = max(4, int(ch * 0.15))
                    best_box = [
                        x - pad_x,
                        lower_y0 + y - pad_y,
                        x + cw + pad_x,
                        lower_y0 + y + ch + pad_y
                    ]

        return best_box

    @staticmethod
    def _clip_bbox(bbox, max_w, max_h):
        x1, y1, x2, y2 = bbox
        return [
            max(0, min(int(x1), max_w - 1)),
            max(0, min(int(y1), max_h - 1)),
            max(0, min(int(x2), max_w)),
            max(0, min(int(y2), max_h))
        ]

roi_service = ROIService()
