# Short Documentation

## Approach
We build a modular OCR pipeline for receipts. The workflow includes image preprocessing, text recognition, structured information extraction, and summary generation. Each receipt is converted to JSON with confidence scores per field.

## Architecture
- `receipts_ocr/preprocess.py`: cleans images before OCR by converting to grayscale, denoising, deskewing, and contrast enhancement.
- `receipts_ocr/pipeline.py`: performs OCR using EasyOCR and returns text blocks with confidence.
- `receipts_ocr/extractor.py`: finds store names, dates, totals, and item lines with heuristics and regex patterns.
- `receipts_ocr/summary.py`: aggregates spend data across receipts.
- `scripts/process_receipts.py`: CLI entry point to process a directory of images and save structured JSON output.

## Tools Used
- Python 3
- EasyOCR for OCR recognition
- OpenCV for preprocessing
- `python-dateutil` for date parsing
- `pandas` for summary aggregation

## Challenges Faced
- Diverse receipt layouts require flexible heuristics for extracting store name and item lines.
- Noisy images and mixed fonts can reduce OCR quality, so preprocessing is important.
- Confidence scoring needs both OCR confidence and pattern validation.

## Improvements
- Add a fine-tuning layer or custom model for receipt-specific layouts.
- Add layout-aware region detection using object detection.
- Improve item parsing with trained NER or sequence labeling.
