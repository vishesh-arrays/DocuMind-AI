from pathlib import Path
import json
import logging

ROOT = Path(__file__).resolve().parent.parent


def load_config():
    config_path = ROOT / "config.json"
    with config_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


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
