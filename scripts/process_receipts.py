import argparse
import json
import os
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from receipts_ocr.extractor import ReceiptDataExtractor
from receipts_ocr.pipeline import ReceiptOCRPipeline
from receipts_ocr.preprocess import preprocess_image
from receipts_ocr.summary import generate_expense_summary


VALID_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


def collect_images(input_dir: Path) -> List[Path]:
    return sorted(
        [path for path in input_dir.rglob("*") if path.suffix.lower() in VALID_EXTENSIONS]
    )


def process_receipt(image_path: Path, reader: ReceiptOCRPipeline) -> dict:
    image = preprocess_image(str(image_path))
    ocr_results = reader.recognize_text(image)
    extractor = ReceiptDataExtractor(ocr_results)
    structured = extractor.extract_structured_data()
    structured["metadata"] = {
        "source_path": str(image_path),
        "raw_line_count": len(ocr_results),
    }
    structured["low_confidence_fields"] = [
        field for field, value in structured.items()
        if isinstance(value, dict) and value.get("confidence", 0) < 0.7
    ]
    return structured


def write_json(output_path: Path, data: dict) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def main(args: argparse.Namespace) -> None:
    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    image_paths = collect_images(input_dir)
    if not image_paths:
        raise SystemExit(f"No receipt images found in {input_dir}")

    reader = ReceiptOCRPipeline(languages=["en"], gpu=args.gpu)
    receipts = []

    for image_path in image_paths:
        print(f"Processing {image_path.name}")
        receipt = process_receipt(image_path, reader)
        receipts.append(receipt)
        output_file = output_dir / f"{image_path.stem}.json"
        write_json(output_file, receipt)

    summary = generate_expense_summary(receipts)
    write_json(output_dir / "expense_summary.json", summary)
    print(f"Processed {len(receipts)} receipts")
    print(f"Written structured JSON and summary to {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process receipt images into structured JSON.")
    parser.add_argument("--input-dir", required=True, help="Directory containing receipt images")
    parser.add_argument("--output-dir", required=True, help="Directory to write JSON output")
    parser.add_argument("--gpu", action="store_true", help="Enable GPU for EasyOCR if available")
    args = parser.parse_args()
    main(args)
