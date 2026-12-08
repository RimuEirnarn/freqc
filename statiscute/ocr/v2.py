import cv2
import pytesseract
import re

def gray(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img


def upscale(g, min_h=1400):
    h = g.shape[0]
    if h >= min_h:
        return g
    s = min_h / h
    return cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)


def fix_polarity(g):
    """Tesseract prefers dark text on a light background."""
    return cv2.bitwise_not(g) if g.mean() < 127 else g


def denoise(g):
    return cv2.medianBlur(g, 3)


def otsu(g):
    return cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]


def adaptive(g):
    return cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                cv2.THRESH_BINARY, 31, 15)


def pad(g):
    return cv2.copyMakeBorder(g, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)

PIPELINES = {
    "plain":    [gray, upscale, fix_polarity, pad],
    "otsu":     [gray, upscale, fix_polarity, denoise, otsu, pad],
    "adaptive": [gray, upscale, fix_polarity, denoise, adaptive, pad],
}
PSMS = (6, 4, 11)   # block, column, sparse text
NUM = re.compile(r"\d+")


def _run(img, steps, psm, xcfg: str = ""):
    for step in steps:
        img = step(img)
    cfg = f"--psm {psm} -c tessedit_char_whitelist=0123456789"
    if xcfg:
        cfg = xcfg
    d = pytesseract.image_to_data(img, config=cfg, output_type=pytesseract.Output.DICT)
    nums, confs = [], []
    for text, conf in zip(d["text"], d["conf"]):
        if NUM.fullmatch(text.strip()) and float(conf) >= 0:
            nums.append(int(text))
            confs.append(float(conf))
    return nums, confs


def init_ocr(path: str, ocr_config: str = ""):
    image = cv2.imread(path)
    if image is None:
        raise FileNotFoundError(path)

    best = ([], [], "none")
    best_score = -1.0
    for name, steps in PIPELINES.items():
        for psm in PSMS:
            nums, confs = _run(image, steps, psm, xcfg=ocr_config)
            score = sum(confs)        # more tokens AND higher confidence wins
            if score > best_score:
                best, best_score = (nums, confs, f"{name}/psm{psm}"), score

    nums, confs, label = best
    if True:
        low = sum(c < 60 for c in confs)
        print(f"OCR: {len(nums)} numbers via {label}, {low} low-confidence")
    nums.sort()
    return [], nums
