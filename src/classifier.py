from pathlib import Path
import joblib
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline

from src.utils import load_config, project_path, get_logger


def build_model():
    """Lightweight text classifier; suitable for small local Windows machines."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True,
            max_features=30000
        )),
        ("classifier", LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            C=1.0,
            random_state=42
        ))
    ])


def load_training_data():
    config = load_config()
    csv_path = project_path(config["training_csv"])
    if not csv_path.exists():
        raise FileNotFoundError(f"Training CSV not found: {csv_path}")

    data = pd.read_csv(csv_path)
    required = {"text", "label"}
    if not required.issubset(data.columns):
        raise ValueError("Training CSV must contain columns named: text,label")

    data = data.dropna(subset=["text", "label"]).copy()
    data["text"] = data["text"].astype(str).str.strip()
    data["label"] = data["label"].astype(str).str.strip()
    data = data[(data["text"] != "") & (data["label"] != "")]
    data = data.drop_duplicates(subset=["text", "label"]).reset_index(drop=True)

    # The same text assigned to different labels makes evaluation misleading.
    conflicts = data.groupby("text")["label"].nunique()
    conflicts = conflicts[conflicts > 1]
    if not conflicts.empty:
        examples = "; ".join(repr(x[:70]) for x in conflicts.index[:3])
        raise ValueError(f"Some identical texts have conflicting labels: {examples}")

    counts = data["label"].value_counts()
    if len(counts) < 2:
        raise ValueError("Add at least two different categories to the training CSV.")
    if counts.min() < 2:
        raise ValueError("Each category needs at least 2 labelled examples.")
    return data


def model_file():
    config = load_config()
    folder = project_path(config["model_dir"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "document_classifier.joblib"


def train_classifier():
    logger = get_logger()
    try:
        data = load_training_data()
        X, y = data["text"].tolist(), data["label"].tolist()
        labels = sorted(data["label"].unique().tolist())
        class_count = len(labels)
        min_class_rows = int(data["label"].value_counts().min())

        print("\n--- Classifier evaluation ---")
        print(f"Examples: {len(data)} | Categories: {class_count}")
        print("Evaluation uses stratified cross-validation where the dataset permits it.")
        if min_class_rows >= 3 and len(data) >= 9:
            folds = min(5, min_class_rows)
            cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
            evaluation_model = build_model()
            predictions = cross_val_predict(evaluation_model, X, y, cv=cv)
            print(f"Evaluation: {folds}-fold stratified cross-validation")
        else:
            test_count = max(class_count, round(len(data) * 0.25))
            test_count = min(test_count, len(data) - class_count)
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_count, random_state=42, stratify=y
            )
            evaluation_model = build_model()
            evaluation_model.fit(X_train, y_train)
            predictions = evaluation_model.predict(X_test)
            y = list(y_test)
            print("Evaluation: stratified holdout (dataset too small for cross-validation)")

        print(f"Accuracy: {accuracy_score(y, predictions):.3f}")
        print("\nPer-category precision / recall / F1:")
        print(classification_report(y, predictions, labels=labels, zero_division=0))
        matrix = confusion_matrix(y, predictions, labels=labels)
        print("Confusion matrix (rows = actual, columns = predicted):")
        print("Labels:", " | ".join(labels))
        for label, row in zip(labels, matrix):
            print(f"{label}: " + " | ".join(str(int(value)) for value in row))
        print("\nNote: a small or narrow dataset can produce unstable scores. Add varied real examples before relying on predictions.")

        # The deployed model is trained on every clean labelled example.
        final_model = build_model()
        final_model.fit(data["text"].tolist(), data["label"].tolist())
        artifact = {
            "model": final_model,
            "labels": labels,
            "training_rows": len(data),
            "feature_type": "word and bigram TF-IDF",
            "evaluation": "stratified cross-validation" if min_class_rows >= 3 and len(data) >= 9 else "stratified holdout"
        }
        joblib.dump(artifact, model_file())
        print(f"\nFinal model saved to: {model_file()}")
        logger.info("Classifier trained on %s rows and %s categories", len(data), class_count)
        return True
    except Exception as exc:
        logger.exception("Classifier training failed")
        print(f"\nTraining failed: {exc}")
        return False


def load_model():
    path = model_file()
    if not path.exists():
        raise FileNotFoundError("No trained model found. Choose 'Train / retrain' first.")
    artifact = joblib.load(path)
    return artifact["model"] if isinstance(artifact, dict) else artifact


def classify_text(text):
    if not str(text).strip():
        raise ValueError("Enter some text to classify.")
    model = load_model()
    probabilities = model.predict_proba([text])[0]
    labels = model.classes_
    best_index = int(probabilities.argmax())
    config = load_config()
    threshold = float(config.get("review_threshold", 0.55))
    confidence = float(probabilities[best_index])
    category = str(labels[best_index]) if confidence >= threshold else "Needs review"
    return {
        "category": category,
        "predicted_category": str(labels[best_index]),
        "confidence": confidence,
        "needs_review": confidence < threshold,
        "probabilities": {str(label): float(score) for label, score in zip(labels, probabilities)}
    }
