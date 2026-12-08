from typing import ParamSpec

from statiscute.ocr.v1 import init_ocr as v1
from statiscute.ocr.v2 import init_ocr as v2

TABLE = {
    1: v1,
    2: v2
}
def use(version: int = 1):
    return TABLE[version]