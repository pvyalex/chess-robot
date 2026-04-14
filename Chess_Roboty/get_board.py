import cv2
import numpy as np
from ultralytics import YOLO

def _order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).reshape(-1)
    rect[0] = pts[np.argmin(s)]   # TL
    rect[2] = pts[np.argmax(s)]   # BR
    rect[1] = pts[np.argmin(d)]   # TR
    rect[3] = pts[np.argmax(d)]   # BL
    return rect

def _quad_from_mask(mask_u8: np.ndarray) -> np.ndarray:
    k = np.ones((7, 7), np.uint8)
    m = cv2.morphologyEx(mask_u8, cv2.MORPH_CLOSE, k, iterations=2)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN,  k, iterations=1)

    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        raise RuntimeError("Nu am gasit conturul tablei in masca.")

    c = max(cnts, key=cv2.contourArea)
    peri = cv2.arcLength(c, True)
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)

    if len(approx) == 4:
        quad = approx.reshape(4, 2).astype(np.float32)
    else:
        rect = cv2.minAreaRect(c)
        quad = cv2.boxPoints(rect).astype(np.float32)

    return _order_points(quad)

def calibrate_board_from_image(calib_bgr: np.ndarray, model_path: str, out_size: int = 1024):
    model = YOLO(model_path)
    res = model.predict(source=calib_bgr, imgsz=1024, conf=0.25, iou=0.5, verbose=False)[0]

    if res.masks is None or len(res.masks.data) == 0:
        raise RuntimeError("Modelul nu a detectat tabla in poza de calibrare.")

    h, w = calib_bgr.shape[:2]
    confs = res.boxes.conf.cpu().numpy() if res.boxes is not None else np.ones(len(res.masks.data))
    k = int(np.argmax(confs))

    mask = (res.masks.data[k].cpu().numpy() > 0.5).astype(np.uint8) * 255
    mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

    src_quad = _quad_from_mask(mask)
    dst_quad = np.array([[0, 0], [out_size - 1, 0], [out_size - 1, out_size - 1], [0, out_size - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src_quad, dst_quad)

    return M, out_size, out_size

def warp_board(image_bgr: np.ndarray, M, w: int, h: int):
    return cv2.warpPerspective(image_bgr, M, (w, h), flags=cv2.INTER_CUBIC)