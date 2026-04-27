import easyocr
from typing import List, Tuple
import numpy as np


class ReceiptOCRPipeline:
    def __init__(self, languages=None, gpu=False):
        self.languages = languages or ["en"]
        self.reader = easyocr.Reader(self.languages, gpu=gpu)

    def recognize_text(self, image: np.ndarray) -> List[Tuple[List[List[float]], str, float]]:
        raw_results = self.reader.readtext(image, detail=1, paragraph=False)
        return raw_results
