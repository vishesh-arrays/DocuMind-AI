from pathlib import Path
import csv

from src.ocr_engine import extract_document, SUPPORTED_EXTENSIONS
from src.classifier import classify_text, model_file
from src.utils import load_config, project_path, ensure_project_dirs, get_logger

PLACEHOLDER_NAMES = {"put_your_files_here.txt"}


def process_files(files=None):
    """Extract supplied files; optionally classify them, or process data/input."""
    ensure_project_dirs()
    logger = get_logger()
    config = load_config()
    input_dir = project_path(config["input_dir"])
    output_dir = project_path(config["output_dir"])
    text_dir = output_dir / "extracted_text"
    text_dir.mkdir(parents=True, exist_ok=True)

    if files is None:
        files = sorted(
            p for p in input_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
            and p.name.lower() not in PLACEHOLDER_NAMES
        )
    else:
        files = [Path(p) for p in files if Path(p).suffix.lower() in SUPPORTED_EXTENSIONS]

    results, successful, failed = [], 0, 0
    auto_classify = bool(config.get("auto_classify", False))
    for index, path in enumerate(files, start=1):
        try:
            text, ocr_confidence = extract_document(path)
            if not text.strip():
                raise ValueError("No text could be extracted. Check image quality or document contents.")

            # OCR/document processing must not depend on a trained classifier.
            # Classification is opt-in and failures do not discard extracted text.
            result = None
            classification_status = "disabled"
            if auto_classify:
                if model_file().exists():
                    try:
                        result = classify_text(text)
                        classification_status = "success"
                    except Exception as classify_error:
                        classification_status = f"unavailable: {classify_error}"
                        logger.warning("Classification skipped for %s: %s", path, classify_error)
                else:
                    classification_status = "no trained model"

            output_text = text_dir / f"{path.stem}.txt"
            suffix_number = 2
            while output_text.exists():
                output_text = text_dir / f"{path.stem}_{suffix_number}.txt"
                suffix_number += 1
            output_text.write_text(text, encoding="utf-8")
            row = {
                "file": path.name, "status": "success",
                "category": result["category"] if result else "Not classified",
                "predicted_category": result["predicted_category"] if result else "",
                "model_probability": round(result["confidence"], 4) if result else "",
                "needs_review": result["needs_review"] if result else False,
                "classification_status": classification_status,
                "ocr_average_confidence": round(ocr_confidence, 4) if ocr_confidence is not None else "",
                "extracted_text_file": str(output_text.relative_to(output_dir)),
                "extracted_text": text,
                "probabilities": result["probabilities"] if result else {},
            }
            results.append(row)
            successful += 1
        except Exception as exc:
            logger.exception("Failed processing %s", path)
            results.append({"file": path.name, "status": f"error: {exc}", "category": "Error",
                            "predicted_category": "", "model_probability": "", "needs_review": True,
                            "classification_status": "not run", "ocr_average_confidence": "", "extracted_text_file": "",
                            "extracted_text": "", "probabilities": {}})
            failed += 1

    report = output_dir / "predictions.csv"
    fields = ["file", "status", "category", "predicted_category", "model_probability",
              "needs_review", "classification_status", "ocr_average_confidence", "extracted_text_file"]
    with report.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{k: row.get(k, "") for k in fields} for row in results])
    return {"results": results, "successful": successful, "failed": failed,
            "report": report, "text_dir": text_dir}


def process_input_folder():
    summary = process_files()
    print(f"\nFinished. Successful: {summary['successful']} | Failed: {summary['failed']}")
    print(f"Report: {summary['report']}")
    print(f"Extracted text: {summary['text_dir']}")
