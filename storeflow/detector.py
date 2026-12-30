"""YOLOX-Tiny ONNX, COCO class 0 only. No access to reference trajectories."""

import hashlib
from pathlib import Path
import os
import urllib.request

import cv2
import numpy as np
import onnxruntime as ort

MODEL = Path("models/yolox_tiny.onnx")
URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx"
SHA256 = "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7"


def ready():
    return MODEL.is_file() and hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA256


class Detector:
    def __init__(self, cfg):
        if not ready():
            raise ValueError("Missing or invalid YOLOX-Tiny. Run make model.")
        self.low = cfg.low
        self.scale = cfg.scale
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        self.net = ort.InferenceSession(
            str(MODEL), options, providers=["CPUExecutionProvider"]
        )
        coords = []
        for stride in (8, 16, 32):
            size = 416 // stride
            coords.extend((x, y, stride) for y in range(size) for x in range(size))
        self.grid = np.asarray(coords, np.float32)

    def __call__(self, bgr):
        h, w = bgr.shape[:2]
        ratio = self.scale / max(w, h)
        canvas = np.full((416, 416, 3), 114, np.uint8)
        rw, rh = max(1, int(w * ratio)), max(1, int(h * ratio))
        canvas[:rh, :rw] = cv2.resize(bgr, (rw, rh))
        tensor = np.ascontiguousarray(canvas.transpose(2, 0, 1)[None], dtype=np.float32)
        pred = self.net.run(None, {"images": tensor})[0][0]
        score = pred[:, 4] * pred[:, 5]
        keep = score >= self.low
        if not keep.any():
            return []
        p, g, s = pred[keep], self.grid[keep], score[keep]
        mid = (p[:, :2] + g[:, :2]) * g[:, 2:]
        wh = np.exp(p[:, 2:4]) * g[:, 2:]
        tl = mid - wh * 0.5
        rect = np.column_stack((tl, wh))
        ids = cv2.dnn.NMSBoxes(rect.tolist(), s.tolist(), self.low, 0.5)
        corners = np.clip(np.column_stack((tl, tl + wh)) / [rw, rh, rw, rh], 0, 1)
        return [
            (*corners[i].tolist(), float(s[i]))
            for i in ids
            if corners[i, 2] > corners[i, 0] and corners[i, 3] > corners[i, 1]
        ]


if __name__ == "__main__":
    if not ready():
        MODEL.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(URL, timeout=60) as response:
            binary = response.read(22_000_000)
        if hashlib.sha256(binary).hexdigest() != SHA256:
            raise SystemExit("Unexpected model checksum, download discarded")
        temp = MODEL.with_suffix(f".{os.getpid()}.part")
        temp.write_bytes(binary)
        temp.replace(MODEL)
    print(f"Verified {MODEL} sha256 {SHA256}")
