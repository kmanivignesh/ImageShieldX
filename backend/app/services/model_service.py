import time
import os
import torch
import cv2
import numpy as np
from ultralytics import YOLO
from backend.app.config import MODEL_PATH, DEVICE, DEFAULT_CONF_THRESHOLD, DEFAULT_INFERENCE_SIZE

class ModelService:
    def __init__(self):
        self.model = None
        self.checkpoint_path = MODEL_PATH
        self.classes = {}
        self.device = DEVICE
        self.load_model()

    def load_model(self):
        if not os.path.exists(self.checkpoint_path):
            print(f"[ModelService] WARNING: Checkpoint not found at {self.checkpoint_path}")
            return False

        try:
            self.model = YOLO(self.checkpoint_path)
            # Read class names directly from checkpoint
            self.classes = self.model.names if hasattr(self.model, 'names') else {}
            print(f"[ModelService] Loaded YOLO checkpoint from {self.checkpoint_path} on {self.device}")
            print(f"[ModelService] Classes: {self.classes}")
            return True
        except Exception as e:
            print(f"[ModelService] ERROR loading model: {e}")
            self.model = None
            return False

    def is_ready(self) -> bool:
        return self.model is not None

    def get_classes_list(self):
        if not self.classes:
            return []
        if isinstance(self.classes, dict):
            return [self.classes[k] for k in sorted(self.classes.keys())]
        return list(self.classes)

    def predict_document(self, image_path: str, conf_threshold: float = DEFAULT_CONF_THRESHOLD):
        """
        Runs document-level detection on input image.
        Returns document class, confidence, bounding box [x1, y1, x2, y2], and inference time.
        """
        if not self.is_ready():
            return {
                "detected": False,
                "document_class": "unknown",
                "confidence": 0.0,
                "bbox": None,
                "inference_time_ms": 0.0,
                "all_detections": []
            }

        start_time = time.time()
        results = self.model(image_path, conf=conf_threshold, device=self.device, imgsz=DEFAULT_INFERENCE_SIZE, verbose=False)
        elapsed_ms = (time.time() - start_time) * 1000.0

        detections = []
        best_det = None
        highest_conf = -1.0

        for r in results:
            for b in r.boxes:
                cls_id = int(b.cls[0])
                cls_name = self.classes.get(cls_id, f"class_{cls_id}")
                conf = float(b.conf[0])
                xyxy = b.xyxy[0].cpu().numpy().astype(int).tolist()
                det = {
                    "class_name": cls_name,
                    "confidence": round(conf, 4),
                    "bbox": xyxy
                }
                detections.append(det)
                if conf > highest_conf:
                    highest_conf = conf
                    best_det = det

        if best_det:
            return {
                "detected": True,
                "document_class": best_det["class_name"],
                "confidence": best_det["confidence"],
                "bbox": best_det["bbox"],
                "inference_time_ms": round(elapsed_ms, 2),
                "all_detections": detections
            }

        return {
            "detected": False,
            "document_class": "unknown",
            "confidence": 0.0,
            "bbox": None,
            "inference_time_ms": round(elapsed_ms, 2),
            "all_detections": []
        }

model_service = ModelService()
