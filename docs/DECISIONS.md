# DocuMind AI — Technical Decisions

## OCR
- Tesseract remains the initial printed-text OCR engine.
- PP-OCRv5 Mobile is an alternative to benchmark.
- PaddleOCR-VL is experimental until performance is evaluated.
- Handwriting recognition will use a separately evaluated model.
- No OCR engine will be replaced without comparative testing.

## Machine Learning Classification
- TF-IDF and Logistic Regression remain the baseline.
- Classification is optional and disabled by default.
- Classification must not prevent document extraction.

## Embeddings and Retrieval
- Current embedding model: nomic-embed-text.
- Current vector database: ChromaDB.
- Retrieval uses semantic candidates and lightweight lexical reranking.
- Relevance filtering should reject unsupported evidence.

## Answer Generation
- Current chat model: Qwen3 4B.
- Standard answers must rely on retrieved document evidence.
- Explain may provide additional general context, clearly separated.
- The application should abstain when sufficient evidence is unavailable.

## OCR Post-processing
- LLM correction is experimental.
- Original OCR text must always be preserved.
- Corrections must not introduce unsupported information.

## Hardware Constraints
- Development target includes Windows systems with 8 GB RAM.
- Prefer lightweight models and CPU-compatible options.
- Large vision-language models require benchmarking before adoption.

## General Principles
- Prefer modular architecture.
- Avoid unnecessary dependencies.
- Preserve existing functionality.
- Test before merging significant changes.
