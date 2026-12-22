from pathlib import Path
import copy
import json
import logging

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG = {
    "app_name": "DocuMind AI",
    "input_dir": "data/input",
    "training_csv": "data/training/training_data.csv",
    "output_dir": "output",
    "model_dir": "models",
    "review_threshold": 0.55,
    "ocr": {
        "enabled": True,
        "tesseract_cmd": "",
        "language": "eng",
        "pdf_dpi": 220,
        "max_image_dimension": 2600,
        "psm": 3,
        "timeout_seconds": 60,
        "tesseract_threads": 2,
    },
    "rag": {
        "enabled": True,
        "db_dir": "rag_db",
        "collection_name": "my_documents",
        "embedding_model": "nomic-embed-text",
        "chat_model": "qwen3:4b",
        "chunk_size": 1200,
        "chunk_overlap": 160,
        "top_k": 4,
        "batch_size": 32,
        "embedding_batch_size": 8,
        "semantic_fallback_distance": 0.78,
        "remove_stale_sources": False,
    },
    "ui": {"theme": "dark"},
    "auto_classify": False,
}


def load_config():
    """Load local settings and supply defaults for missing configuration."""
    config_path = ROOT / "config.json"

    if not config_path.exists():
        example_path = ROOT / "config.example.json"

        if example_path.exists():
            config_path.write_text(
                example_path.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        else:
            config_path.write_text(
                json.dumps(DEFAULT_CONFIG, indent=4) + "\n",
                encoding="utf-8",
            )

    with config_path.open("r", encoding="utf-8") as handle:
        loaded = json.load(handle)

    if not isinstance(loaded, dict):
        raise ValueError("config.json must contain a JSON object.")

    def merge_defaults(defaults, values):
        for key, default_value in defaults.items():
            if key not in values:
                values[key] = copy.deepcopy(default_value)
            elif isinstance(default_value, dict):
                if not isinstance(values[key], dict):
                    values[key] = copy.deepcopy(default_value)
                else:
                    merge_defaults(default_value, values[key])

        return values

    return merge_defaults(DEFAULT_CONFIG, loaded)


def project_path(value):
    return ROOT / value


def ensure_project_dirs():
    config = load_config()
    for key in ("input_dir", "output_dir", "model_dir"):
        project_path(config[key]).mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "training").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)


def get_logger():
    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    logger = logging.getLogger("documind")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_dir / "documind.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    return logger
