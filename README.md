# DocuMind AI — Windows Desktop Edition

A local-first document intelligence workspace with OCR, a lightweight ML classifier and optional local RAG.

## Features

- **Desktop GUI:** add documents, process files, train the classifier and chat with indexed documents.
- **Dark / light themes:** switch from the header; the selected theme is saved in `config.json`.
- **Persistent chat view:** conversation messages and an unfinished question remain available when navigating between pages or switching themes during generation.
- **Readable answer styling:** speaker labels, answer text and headings use distinct font sizes and colours; source details stay in a separate viewer.
- **Subtle blue feather accent:** a quiet lower-right background detail that adapts to the selected theme.
- **Document extraction:** selectable-text PDFs, scanned PDFs (PDFium rendering + Tesseract OCR), DOCX paragraphs/tables, TXT, Markdown and common image formats.
- **Optional document classification:** word/bigram TF-IDF + Logistic Regression, with evaluation metrics when the dataset permits. Classification is a separate tool; OCR and RAG do not depend on it.
- **Optional local RAG:** ChromaDB retrieval + Ollama embeddings and chat model.
- **Hybrid retrieval:** semantic retrieval candidates are reranked with lightweight lexical matching / reciprocal-rank fusion.
- **Grounded answers:** standard Send mode is restricted to retrieved passages, filters weak matches and asks the model to cite source chunks. Use the separate **View sources** action to inspect concise excerpts, filenames, page numbers and chunk IDs.
- **Explain action:** provides a document-based explanation and a separate, explicitly labelled section for additional general context.
- **On-demand sources:** supporting excerpts open separately instead of filling the chat with long evidence paragraphs.
- **Background processing:** OCR, training and indexing run away from the GUI thread so the interface remains responsive.

## Requirements

- Windows 10/11 and Python 3.10+
- Tesseract OCR installed separately for image/scanned-PDF OCR.
- Ollama installed and running for optional RAG.

## Start

1. Extract the project ZIP to a normal folder.
2. Double-click `START.bat`.
3. On first launch, the app installs the core Python dependencies.
4. Use **Documents → Add files** to import PDFs, DOCX, TXT, Markdown or photos.
5. Choose **Process all** to extract text. Classification is optional and disabled by default; set `auto_classify` to `true` in `config.json` if you want the trained classifier to label documents during processing.
6. Choose **Ask documents → Index / update knowledge** before asking document questions. Re-index documents after installing this update so old OCR-noise chunks are replaced.

If Tesseract is not on PATH, set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe`. OCR failures are reported as processing errors and are not inserted into document text. The known standalone `Scan to Download` watermark is filtered during extraction.

## Optional RAG setup

Install Ollama, then run in PowerShell:

```powershell
ollama pull nomic-embed-text
ollama pull qwen3:4b
```

Then double-click `INSTALL_RAG.bat`. The project stores its ChromaDB data in its own `rag_db` folder.

## Using Ask documents

- **Send:** answers only from retrieved passages. If the passages do not support an answer, the assistant is instructed to say so.
- **Explain:** separates its response into `DOCUMENT-BASED EXPLANATION` and `EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)`.
- **View sources:** open the separate source viewer to inspect concise supporting excerpts, filenames, page numbers and chunk IDs. Always compare important claims with the original file.

RAG grounding is improved, not guaranteed. A local language model can still make mistakes, so the displayed evidence is important.

## Classifier notes

The included CSV is a small demonstration dataset with 36 examples across three categories. Cross-validation provides a more informative evaluation than a single tiny holdout, but the scores will still be unstable on such a small dataset. Add many varied, representative examples to `data/training/training_data.csv` and retrain before relying on the categories. The probability threshold is a review heuristic, not a guarantee of correctness. Automatic classification is disabled by default (`auto_classify: false`) so document extraction does not depend on the classifier.

## OCR model evaluation

Tesseract remains the default OCR engine in this build. Alternative OCR engines have not yet been integrated. See [OCR_MODEL_EVALUATION.md](OCR_MODEL_EVALUATION.md) for the candidate comparison and the reason we are benchmarking a lightweight PaddleOCR model before considering PaddleOCR-VL.

## Supported formats

| Format | Capability |
|---|---|
| PDF | Extracts selectable text; scanned/image-only pages are rendered and OCR-processed |
| DOCX | Extracts paragraphs and table cells |
| TXT / MD | Reads text directly |
| PNG / JPG / JPEG / TIFF / BMP / WEBP | OCR of visible text with Tesseract |

OCR can misread low-quality, rotated or faint scans. Check extracted text against the original.

## Data and privacy

Files copied through the GUI are stored under `data/input`. Extracted text and reports are stored under `output`. RAG embeddings are stored in `rag_db`. Ollama inference uses the configured local models, but do not assume every optional dependency or external service is offline without checking configuration. Do not publish private documents, extracted text, trained personal data or the local RAG database to a public repository.

## Project layout

```text
DocuMind_AI_Windows/
├── START.bat
├── INSTALL_RAG.bat
├── main.py
├── app/gui.py
├── src/
│   ├── ocr_engine.py
│   ├── pipeline.py
│   ├── classifier.py
│   ├── rag_engine.py
│   └── utils.py
├── data/training/
├── models/
├── output/
└── rag_db/
```

### OCR note for scanned PDFs

Selectable-text PDF pages can still be indexed when Tesseract is unavailable. Scanned/image-only pages require Tesseract OCR; if it is missing, DocuMind reports the affected page numbers and indexes the readable pages rather than rejecting the whole PDF. To OCR every scanned page, install Tesseract for Windows and set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe` (commonly `C:\\Program Files\\Tesseract-OCR\\tesseract.exe`). Then run **Index / update knowledge** again.

### Qwen3 answer generation

The RAG chat request disables Qwen3's separate thinking output when the installed Ollama API supports it, and retries once if no final answer text is returned. Keep the chat model name in `config.json` aligned with the model shown by `ollama list`.


## License

Copyright (c) 2026 Vishesh Gupta

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.
