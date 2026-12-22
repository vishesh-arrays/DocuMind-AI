# DocuMind AI — Changelog

Significant project changes are recorded here.

## 2026-12-16 — Initial GitHub Baseline

- Created private GitHub repository.
- Added initial application source code.
- Added OCR, RAG and classification modules.
- Added GUI and application entry points.
- Added requirements and setup scripts.
- Added OCR model evaluation documentation.
- Added example configuration.
- Excluded local documents, databases, logs and generated artifacts.

### Initial Commit
b2e4f46 — chore: establish DocuMind AI baseline

### Verification Still Required
- Full Windows GUI testing.
- Real Ollama and ChromaDB testing.
- Tesseract and scanned PDF testing.

## 2026-12-16 — RAG Generation Completion Fix

- Increased the initial output budget for grounded answers and explanations.
- Added a larger-budget retry when Ollama reports that generation stopped at its output limit.
- Added compatibility for dictionary and typed Ollama response objects.
- If the retry also hits the output limit, DocuMind now withholds the answer and reports the truncation instead of presenting it as complete.
- Added focused unit tests that simulate Ollama responses without requiring a running Ollama server.

### Verification
- Python compilation: passed.
- Focused generation tests: 4 passed.
- Real Qwen3:4b tests on Windows: required.
