"""
Iris Recognition Engine
Uses OpenCV for detection and a Daugman-inspired IrisCode for matching.

Pipeline:
  1. Capture frame from IP camera (RTSP / HTTP MJPEG)
  2. Detect eye region with Haar cascade
  3. Detect pupil (HoughCircles) and iris boundary
  4. Normalise iris strip (rubber-sheet model, 64×512)
  5. Encode with 2D Gabor wavelets → 2048-bit IrisCode
  6. Match via Hamming distance

All heavy work runs in a background thread so the GUI never blocks.
"""

import cv2
import numpy as np
import threading
from dataclasses import dataclass
from typing import Optional, Tuple
import logging

log = logging.getLogger(__name__)

# ── Haar cascade paths (bundled with OpenCV) ──────────────────────────────────
CV2_DATA = "/home/harshita/iris_attendance/venv/lib/python3.13/site-packages/cv2/data/"
EYE_CASCADE_PATH  = CV2_DATA + "haarcascade_eye.xml"
FACE_CASCADE_PATH = CV2_DATA + "haarcascade_frontalface_default.xml"

IRIS_NORM_HEIGHT = 64
IRIS_NORM_WIDTH  = 512
HAMMING_THRESHOLD = 0.38   # iris codes below this distance are considered a match


@dataclass
class IrisCode:
    """Compact iris feature representation."""
    code: np.ndarray       # shape (2048,) dtype bool
    mask: np.ndarray       # shape (2048,) bool – unreliable bits masked out

    def hamming_distance(self, other: "IrisCode") -> float:
        """Fractional Hamming distance, mask-aware."""
        valid = self.mask & other.mask
        if valid.sum() < 100:
            return 1.0  # too few valid bits
        xor = np.logical_xor(self.code[valid], other.code[valid])
        return float(xor.sum()) / valid.sum()


# ── Gabor filter bank ─────────────────────────────────────────────────────────

def _build_gabor_bank() -> list:
    """8 Gabor kernels at 4 frequencies × 2 phases."""
    kernels = []
    for freq in [0.1, 0.2, 0.3, 0.4]:
        for theta in [0, np.pi / 2]:
            k = cv2.getGaborKernel(
                ksize=(31, 31), sigma=4.0, theta=theta,
                lambd=1.0 / freq, gamma=1.0, psi=0
            )
            kernels.append(k)
    return kernels


_GABOR_BANK = _build_gabor_bank()


# ── Iris localisation ──────────────────────────────────────────────────────────

def _detect_eye_roi(gray: np.ndarray) -> Optional[Tuple[int,int,int,int]]:
    """Returns (x,y,w,h) of the best eye ROI, or None."""
    eye_cascade = cv2.CascadeClassifier(EYE_CASCADE_PATH)
    eyes = eye_cascade.detectMultiScale(
        gray,
        scaleFactor=1.05,
        minNeighbors=3,
        minSize=(20, 20)
    )
    if len(eyes) == 0:
        return None
    # Pick largest eye
    areas = [w * h for (x, y, w, h) in eyes]
    return tuple(eyes[np.argmax(areas)])


def _locate_pupil(roi: np.ndarray) -> Optional[Tuple[int,int,int]]:
    """Returns (cx, cy, r) of pupil circle using HoughCircles."""
    blurred = cv2.GaussianBlur(roi, (9, 9), 2)
    h, w = roi.shape
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1,
        minDist=w // 4,
        param1=30, param2=20,
        minRadius=int(min(w, h) * 0.03),
        maxRadius=int(min(w, h) * 0.40),
    )
    if circles is None:
        return None
    c = np.round(circles[0, 0]).astype(int)
    return (c[0], c[1], c[2])


def _normalise_iris(roi: np.ndarray, pupil: Tuple[int,int,int],
                    iris_r: int) -> Tuple[np.ndarray, np.ndarray]:
    """
    Daugman rubber-sheet normalisation.
    Returns (normalised strip H×W, valid mask H×W).
    """
    cx, cy, pr = pupil
    H, W = IRIS_NORM_HEIGHT, IRIS_NORM_WIDTH
    strip = np.zeros((H, W), dtype=np.float32)
    mask  = np.ones((H, W),  dtype=bool)

    h, w = roi.shape
    for j in range(W):
        theta = 2 * np.pi * j / W
        for i in range(H):
            r = pr + (iris_r - pr) * i / H
            x = int(cx + r * np.cos(theta))
            y = int(cy + r * np.sin(theta))
            if 0 <= x < w and 0 <= y < h:
                strip[i, j] = roi[y, x]
            else:
                mask[i, j] = False

    return strip, mask


def _encode_iris(strip: np.ndarray, mask: np.ndarray) -> IrisCode:
    """Apply Gabor bank and threshold to produce IrisCode."""
    bits = []
    valid_bits = []
    for kernel in _GABOR_BANK:
        resp = cv2.filter2D(strip, cv2.CV_32F, kernel)
        # Quantise response to 2 bits per filter (sign + magnitude threshold)
        bits.append(resp > 0)
        # Mark noisy (near-zero) responses as unreliable
        valid_bits.append(np.abs(resp) > 0.1)

    code  = np.concatenate([b.flatten() for b in bits]).astype(bool)
    valid = np.concatenate([v.flatten() for v in valid_bits]).astype(bool)

    # Trim / pad to exactly 2048 bits
    code  = code[:2048]  if len(code)  >= 2048 else np.pad(code,  (0, 2048 - len(code)))
    valid = valid[:2048] if len(valid) >= 2048 else np.pad(valid, (0, 2048 - len(valid)))

    flat_mask = mask.flatten()[:2048]
    if len(flat_mask) < 2048:
        flat_mask = np.pad(flat_mask, (0, 2048 - len(flat_mask)))

    return IrisCode(code=code, mask=valid & flat_mask)


# ── Public API ─────────────────────────────────────────────────────────────────

class IrisEngine:
    """Thread-safe iris capture and matching engine."""

    def __init__(self, camera_url: str, threshold: float = HAMMING_THRESHOLD):
        self.camera_url = camera_url
        self.threshold  = threshold
        self._cap: Optional[cv2.VideoCapture] = None
        self._lock = threading.Lock()

    # ── Camera ─────────────────────────────────────────────────────────────

    def open_camera(self) -> bool:
        """Open the IP camera stream. Returns True on success."""
        with self._lock:
            if self._cap and self._cap.isOpened():
                return True
            self._cap = cv2.VideoCapture(self.camera_url)
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return self._cap.isOpened()

    def release_camera(self):
        with self._lock:
            if self._cap:
                self._cap.release()
                self._cap = None

    def read_frame(self) -> Optional[np.ndarray]:
        """Return latest BGR frame, or None on failure."""
        with self._lock:
            if not self._cap or not self._cap.isOpened():
                return None
            ok, frame = self._cap.read()
            return frame if ok else None

    def test_camera(self) -> Tuple[bool, str]:
        """Try to open camera and grab one frame. Returns (success, message)."""
        cap = cv2.VideoCapture(self.camera_url)
        if not cap.isOpened():
            return False, f"Cannot connect to {self.camera_url}"
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            return False, "Connected but no frames received"
        h, w = frame.shape[:2]
        return True, f"Camera OK — {w}×{h} stream active"

    # ── Extraction ─────────────────────────────────────────────────────────

    def extract_iris_code(self, frame: np.ndarray) -> Tuple[Optional[IrisCode], str]:
        """
        Given a BGR frame, detect eye, extract and encode iris.
        Returns (IrisCode | None, status_message).
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        eye_roi = _detect_eye_roi(gray)
        if eye_roi is None:
            return None, "No eye detected — hold steady"

        x, y, w, h = eye_roi
        roi = gray[y:y+h, x:x+w]

        pupil = _locate_pupil(roi)
        if pupil is None:
            return None, "Pupil not found — improve lighting"

        cx, cy, pr = pupil
        iris_r = int(pr * 3.2)   # empirical iris/pupil ratio
        iris_r = min(iris_r, min(w, h) // 2 - 2)

        strip, mask = _normalise_iris(roi, (cx, cy, pr), iris_r)
        code = _encode_iris(strip, mask)
        return code, "Iris captured"

    # ── Scan loop ──────────────────────────────────────────────────────────

    def scan_until_good(
        self,
        callback,          # callback(iris_code, frame) called on success
        error_callback,    # error_callback(msg) called on each failed attempt
        stop_event: threading.Event,
        max_attempts: int = 60,
    ):
        """
        Continuously read frames and try to extract a good IrisCode.
        Runs in the caller's thread (call from a QThread worker).
        """
        attempts = 0
        while not stop_event.is_set() and attempts < max_attempts:
            frame = self.read_frame()
            if frame is None:
                error_callback("Camera not available")
                stop_event.wait(0.5)
                continue

            code, msg = self.extract_iris_code(frame)
            if code is not None:
                callback(code, frame)
                return

            error_callback(msg)
            attempts += 1
            stop_event.wait(0.15)

        if attempts >= max_attempts:
            error_callback("Scan timed out — try again")

    # ── Matching ───────────────────────────────────────────────────────────

    def match(self, probe: IrisCode, gallery: IrisCode) -> Tuple[bool, float]:
        """Returns (is_match, hamming_distance)."""
        dist = probe.hamming_distance(gallery)
        return dist <= self.threshold, dist

    def identify(
        self,
        probe: IrisCode,
        candidates: list,   # list of dicts with key 'iris_template' (IrisCode)
    ) -> Tuple[Optional[dict], float]:
        """
        1-to-N identification.
        Returns (best_match_dict | None, best_distance).
        """
        best_dist = 1.0
        best_match = None
        for cand in candidates:
            tmpl = cand.get("iris_template")
            if tmpl is None:
                continue
            dist = probe.hamming_distance(tmpl)
            if dist < best_dist:
                best_dist = dist
                best_match = cand
        if best_dist <= self.threshold:
            return best_match, best_dist
        return None, best_dist
