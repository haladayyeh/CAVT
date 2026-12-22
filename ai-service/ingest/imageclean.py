# ai-service/ingest/imageclean.py
"""Straighten and clean a page image before OCR (task R3, steps 3 and 4).

straighten()  fixes a small tilt (deskew).
clean()       removes scanner noise: median blur, then black/white with Otsu.
flatten()     evens out the light first (a shadow, a fold or a vignette on the scan), then as clean().
              Without it tesseract reads the speckle of such a page as thousands of "words".

The tilt is measured from the text lines: the angle where the rows of the page are
sharpest (lines of text, then white gaps). It stays right when the scan has a dark
edge or a stamp, where a box around all black pixels gives 0 degrees.

Needs opencv-python (or opencv-python-headless) and numpy. Without them available() is False and OCR
runs on the page as it is.
"""
from __future__ import annotations

try:
    import cv2
    import numpy as np
except ImportError:  # OCR still works, only without the cleanup
    cv2 = np = None

MAX_TILT = 15       # degrees searched on each side
MIN_TILT = 0.4      # smaller tilts are left alone
MIN_SIDE = 100      # pixels; tiny images are left alone


def available() -> bool:
    return cv2 is not None


def tilt(gray) -> float:
    """Degrees to turn the image (positive = counter-clockwise) to level its lines."""
    scale = min(1.0, 900 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.threshold(cv2.medianBlur(small, 3), 0, 255,
                        cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    height, width = ink.shape
    centre = (width / 2, height / 2)

    def sharpness(angle: float) -> float:
        matrix = cv2.getRotationMatrix2D(centre, angle, 1.0)
        turned = cv2.warpAffine(ink, matrix, (width, height), flags=cv2.INTER_NEAREST)
        rows = turned.sum(axis=1, dtype=np.float64)
        return float(((rows[1:] - rows[:-1]) ** 2).sum())

    if not ink.any():
        return 0.0
    rough = max(range(-MAX_TILT, MAX_TILT + 1), key=sharpness)
    return float(max(np.arange(rough - 1, rough + 1.01, 0.2), key=sharpness))


def straighten(gray):
    if min(gray.shape) < MIN_SIDE:
        return gray
    angle = tilt(gray)
    if abs(angle) < MIN_TILT:
        return gray
    height, width = gray.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(gray, matrix, (width, height), flags=cv2.INTER_CUBIC,
                          borderValue=int(np.median(gray)))


def clean(gray):
    return cv2.threshold(cv2.medianBlur(gray, 3), 0, 255,
                         cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]


def flatten(gray):
    """Divide the page by its own background, then black/white with Otsu.

    The background is the page with its ink removed (a wide dilate, then a wide median), so a
    dark corner, a shadow or a horizontal fold becomes plain white and only the ink is left.
    The window follows the size of the page: 51 pixels for a page drawn at 300 dpi.
    """
    window = max(15, (min(gray.shape) // 48) | 1)
    background = cv2.medianBlur(cv2.dilate(gray, np.ones((window // 3 | 1,) * 2, np.uint8)), window)
    even = cv2.divide(gray, background, scale=255)
    return cv2.threshold(cv2.medianBlur(even, 3), 0, 255,
                         cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]


def _apply(image, operation):
    """Run `operation` on a Pillow image; return a new image, or None."""
    if not available():
        return None
    from PIL import Image
    gray = np.asarray(image.convert("L"))
    result = operation(gray)
    return None if result is gray else Image.fromarray(result)


def straightened(image):
    """The image with its tilt corrected, or the same image when it is level."""
    return _apply(image, straighten) or image


def cleaned(image):
    """A black and white copy without scanner noise, or None without OpenCV."""
    return _apply(image, clean)


def flattened(image):
    """A black and white copy with the uneven light removed, or None without OpenCV."""
    return _apply(image, flatten)
