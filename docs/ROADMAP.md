# DocuMind AI — Development Roadmap

## Project Goal
Build a local AI-powered document intelligence application combining OCR,
document classification, semantic search and Retrieval-Augmented Generation.

## Phase 1 — Stable Foundation
- [x] Establish initial project structure.
- [x] Integrate OCR, classification and RAG.
- [x] Add separate Send and Explain actions.
- [x] Add View Sources functionality.
- [x] Make classification optional.
- [ ] Verify the application on Windows.
- [ ] Test the complete indexing and question-answering workflow.

## Phase 2 — RAG Improvements
- [ ] Improve retrieval relevance.
- [ ] Reduce unrelated retrieved chunks.
- [ ] Improve answer accuracy and completeness.
- [ ] Improve source attribution.
- [ ] Test document-based abstention when evidence is insufficient.

## Phase 3 — OCR Improvements
- [ ] Build a repeatable OCR evaluation dataset.
- [ ] Benchmark current Tesseract performance.
- [ ] Evaluate PP-OCRv5 Mobile.
- [ ] Compare OCR accuracy and processing time.
- [ ] Investigate PaddleOCR-VL for complex documents.

## Phase 4 — Handwriting Recognition
- [ ] Inspect the proposed handwriting recognition repository.
- [ ] Understand its model architecture and dependencies.
- [ ] Evaluate handwriting recognition independently.
- [ ] Integrate a suitable model into the OCR pipeline.

## Phase 5 — OCR Post-processing
- [ ] Investigate conservative LLM-based OCR correction.
- [ ] Preserve original OCR output.
- [ ] Compare corrected output against the original.
- [ ] Prevent unsupported text additions.

## Phase 6 — Application Improvements
- [ ] Improve GUI typography and readability.
- [ ] Improve document management.
- [ ] Improve error handling and logging.
- [ ] Add useful automated tests.

## Development Rules
- Preserve working features.
- Benchmark before replacing existing models.
- Prefer lightweight solutions where possible.
- Keep the application usable offline where practical.
- Never treat generated answers as document evidence.
- Record significant decisions and changes.
