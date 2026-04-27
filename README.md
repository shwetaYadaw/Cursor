# Receipt OCR and Structured Extraction

This project implements a receipt OCR pipeline that preprocesses images, extracts text using OCR, and converts it into structured JSON with confidence scoring.

## Features
- Image preprocessing: denoising, deskewing, contrast adjustment
- OCR text extraction using EasyOCR
- Field extraction: store name, transaction date, item list, item prices, total amount
- Confidence-aware outputs with OCR and heuristic scoring
- Expense summary generation: total spend, transactions count, spend per store

## Installation
1. Create a Python environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

## Usage
```powershell
python scripts\process_receipts.py --input-dir receipts --output-dir output
```

This writes one JSON file per receipt in `output/` and a summary file named `expense_summary.json`.

## Notes
- The code is designed for receipt images with diverse layouts and real-world noise.
- Low-confidence fields are flagged in the JSON output.
- If you want to change OCR settings, edit `receipts_ocr/pipeline.py`.
