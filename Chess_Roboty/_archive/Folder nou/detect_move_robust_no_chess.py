import cv2
import numpy as np
import typing

# -----------------------------
# Config
# -----------------------------
FLIP_H = True   # oglinda stanga-dreapta
FLIP_V = True   # oglinda sus-jos

# -----------------------------
# Preprocess
# -----------------------------
def _preprocess(gray: np.ndarray) -> np.ndarray:
    g = cv2.GaussianBlur(gray, (5, 5), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    g = clahe.apply(g)
    return g

def _normalize_frame_to_ref(cur: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """
    Normalizeaza linear cur la distributia ref:
    cur' = a*cur + b, pe baza mean/std (robust-ish).
    """
    cur_f = cur.astype(np.float32)
    ref_f = ref.astype(np.float32)

    mc, sc = float(cur_f.mean()), float(cur_f.std() + 1e-6)
    mr, sr = float(ref_f.mean()), float(ref_f.std() + 1e-6)

    a = sr / sc
    b = mr - a * mc
    out = a * cur_f + b
    return np.clip(out, 0, 255).astype(np.uint8)

# -----------------------------
# Board features
# -----------------------------
def _cell_roi(img: np.ndarray, r: int, c: int, inner_ratio: float):
    h, w = img.shape[:2]
    ch, cw = h // 8, w // 8
    y0, y1 = r * ch, (r + 1) * ch
    x0, x1 = c * cw, (c + 1) * cw
    py = int((1 - inner_ratio) * ch / 2)
    px = int((1 - inner_ratio) * cw / 2)
    yy0, yy1 = y0 + py, y1 - py
    xx0, xx1 = x0 + px, x1 - px
    if yy1 <= yy0 or xx1 <= xx0:
        return img[y0:y1, x0:x1]
    return img[yy0:yy1, xx0:xx1]

def board_intensity_matrix(img_bgr: np.ndarray, inner_ratio: float = 0.6) -> np.ndarray:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = _preprocess(gray)

    M = np.zeros((8, 8), dtype=np.float32)
    for r in range(8):
        for c in range(8):
            roi = _cell_roi(gray, r, c, inner_ratio)
            M[r, c] = float(np.median(roi))
    return M

def board_edge_matrix(img_bgr: np.ndarray, inner_ratio: float = 0.6) -> np.ndarray:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = _preprocess(gray)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)

    E = np.zeros((8, 8), dtype=np.float32)
    for r in range(8):
        for c in range(8):
            roi = _cell_roi(mag, r, c, inner_ratio)
            E[r, c] = float(np.median(roi))
    return E

def _sq_from_rc(r: int, c: int) -> str:
    file_idx = (7 - c) if FLIP_H else c
    rank_idx = (r + 1) if FLIP_V else (8 - r)
    return f"{chr(ord('a') + file_idx)}{rank_idx}"

def _robust_z(x: np.ndarray) -> np.ndarray:
    med = np.median(x)
    mad = np.median(np.abs(x - med)) + 1e-6
    return (x - med) / (1.4826 * mad + 1e-6)

class StableMoveDetector:
    """
    Detector stabil cu:
    - normalizare expunere intre cadre
    - scor compus (intensity + edges)
    - EMA temporal
    - confidence gate
    """
    def __init__(self, inner_ratio=0.6, ema_alpha=0.65, z_min=2.0, top_k=6, conf_ratio_min=1.15):
        self.inner_ratio = inner_ratio
        self.ema_alpha = ema_alpha
        self.z_min = z_min
        self.top_k = top_k
        self.conf_ratio_min = conf_ratio_min

        self.prev_gray: typing.Optional[np.ndarray] = None
        self.prev_I: typing.Optional[np.ndarray] = None
        self.prev_E: typing.Optional[np.ndarray] = None
        self.ema_score: typing.Optional[np.ndarray] = None

    def _extract_features(self, img_bgr: np.ndarray):
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        gray = _preprocess(gray)

        if self.prev_gray is not None:
            gray = _normalize_frame_to_ref(gray, self.prev_gray)

        I = board_intensity_matrix(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), self.inner_ratio)
        E = board_edge_matrix(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), self.inner_ratio)
        return gray, I, E

    def set_reference(self, img_bgr: np.ndarray):
        gray, I, E = self._extract_features(img_bgr)
        self.prev_gray, self.prev_I, self.prev_E = gray, I, E
        self.ema_score = np.zeros((8, 8), dtype=np.float32)

    def detect(self, img_bgr: np.ndarray):
        if self.prev_I is None or self.prev_E is None:
            raise RuntimeError("Reference not set. Call set_reference(img) first.")

        gray, I2, E2 = self._extract_features(img_bgr)

        dI = np.abs(I2 - self.prev_I)
        dE = np.abs(E2 - self.prev_E)

        zI = _robust_z(dI)
        zE = _robust_z(dE)

        score = 0.7 * zI + 0.3 * zE
        score = np.maximum(score, 0)

        # EMA temporal smoothing
        self.ema_score = self.ema_alpha * score + (1 - self.ema_alpha) * self.ema_score
        S = self.ema_score

        idx = np.argsort(S.ravel())[::-1]
        ranked: typing.List[typing.Dict] = []
        for i in idx:
            r, c = divmod(i, 8)
            if S[r, c] < self.z_min:
                continue
            ranked.append({
                "square": _sq_from_rc(r, c),
                "score": float(S[r, c]),
                "zI": float(zI[r, c]),
                "zE": float(zE[r, c]),
                "dI": float(dI[r, c]),
                "dE": float(dE[r, c]),
            })
            if len(ranked) >= self.top_k:
                break

        move_pair = None
        confidence = 0.0
        reliable = False

        if len(ranked) >= 2:
            move_pair = (ranked[0]["square"], ranked[1]["square"])
            s1 = ranked[0]["score"]
            s3 = ranked[2]["score"] if len(ranked) >= 3 else 1e-6
            confidence = float(s1 / (s3 + 1e-6))
            reliable = confidence >= self.conf_ratio_min

        debug = {
            "ranked": ranked,
            "confidence_ratio_top1_top3": confidence,
            "reliable": reliable
        }

        # update reference to current after detection step
        self.prev_gray, self.prev_I, self.prev_E = gray, I2, E2

        return move_pair, debug