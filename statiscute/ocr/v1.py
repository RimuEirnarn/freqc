import re
from sys import stdout

import cv2
import pytesseract

from statiscute.utility import render, config

DEFAULT_CONFIG = "--psm 5 --oem 3 -c tessedit_char_whitelist=0123456789"

def preprocessing_ocr_gray(obj):
    gray = cv2.cvtColor(obj, cv2.COLOR_BGR2GRAY)
    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return gray

def preprocessing_noop(obj):
    return obj


def init_ocr(path: str, preprocessor=preprocessing_ocr_gray, ocr_config=""):
    xcfg = ocr_config or DEFAULT_CONFIG
    image = cv2.imread(path)

    obj = preprocessor(image)
    text = pytesseract.image_to_string(obj, config=xcfg)
    render(f"OCR Data (param = {xcfg!r})")
    render(text)
    config['buffer'].flush()
    if config['buffer'] != stdout:
        print(f"OCR Data (param = {xcfg!r})")
        print(text)
    data = [int(a) for a in re.findall(r"\d+(?:[.,]\d+)?", text)]
    data.sort()
    return [], data

