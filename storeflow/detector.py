"""YOLOX ONNX, COCO class 0 only. No access to reference trajectories."""

import argparse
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


DETAIL = Path("models/yolox_m.onnx")
DETAIL_URL = URL.replace("tiny", "m")
DETAIL_SHA = "21ff6cfdeb53b013bac2249599e55f00bff3cfdfdab37ed7a4620818c1d15b3f"


def info(detail=False):
    if detail:
        return DETAIL, DETAIL_SHA, DETAIL_URL, "YOLOX-M"
    return MODEL, SHA256, URL, "YOLOX-Tiny"


def ready(detail=False):
    path, digest, *_ = info(detail)
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


def exposure(canvas):
    # Lift shadows only in under-exposed footage. Estimate before letterboxing.
    sample = cv2.cvtColor(canvas[::8, ::8], cv2.COLOR_BGR2GRAY)
    level = np.percentile(sample, 85)
    if level >= 145:
        return canvas
    gain = min(3.5, 145 / max(1, level))
    return cv2.convertScaleAbs(canvas, alpha=gain)


class Detector:
    def __init__(self, cfg):
        self.detail = cfg.detail
        path, _, _, name = info(cfg.detail)
        if not ready(cfg.detail):
            target = "crowd-model" if cfg.detail else "model"
            raise ValueError(f"Missing or invalid {name}. Run make {target}.")
        self.size = 640 if cfg.detail else 416
        self.low = cfg.low
        self.scale = self.size if cfg.detail else cfg.scale
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        self.net = ort.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )
        coords = []
        for stride in (8, 16, 32):
            size = self.size // stride
            coords.extend((x, y, stride) for y in range(size) for x in range(size))
        self.grid = np.asarray(coords, np.float32)

    def __call__(self, bgr):
        h, w = bgr.shape[:2]
        ratio = self.scale / max(w, h)
        canvas = np.full((self.size, self.size, 3), 114, np.uint8)
        rw, rh = max(1, int(w * ratio)), max(1, int(h * ratio))
        resized = cv2.resize(bgr, (rw, rh))
        canvas[:rh, :rw] = exposure(resized) if self.detail else resized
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
        ids = cv2.dnn.NMSBoxes(
            rect.tolist(), s.tolist(), self.low, 0.6 if self.detail else 0.5
        )
        corners = np.clip(np.column_stack((tl, tl + wh)) / [rw, rh, rw, rh], 0, 1)
        return [
            (*corners[i].tolist(), float(s[i]))
            for i in ids
            if corners[i, 2] > corners[i, 0] and corners[i, 3] > corners[i, 1]
        ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--detail", action="store_true")
    args = parser.parse_args()
    path, sha, url, _ = info(args.detail)
    if not ready(args.detail):
        path.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(url, timeout=90) as response:
            binary = response.read(103_000_000 if args.detail else 22_000_000)
        if hashlib.sha256(binary).hexdigest() != sha:
            raise SystemExit("Unexpected model checksum, download discarded")
        temp = path.with_suffix(f".{os.getpid()}.part")
        temp.write_bytes(binary)
        temp.replace(path)
    print(f"Verified {path} sha256 {sha}")
