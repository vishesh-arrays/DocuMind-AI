# DocuMind AI — Windows Desktop Edition

A local-first document intelligence workspace combining document extraction, OCR, optional machine-learning classification, and hybrid Retrieval-Augmented Generation (RAG).

DocuMind AI helps you process documents, extract searchable text, organize information, and ask questions using a locally hosted language model.

## Features

- **Desktop GUI:** Add documents, process files, train the classifier, and chat with indexed documents.
- **Dark / light themes:** Switch themes from the header; the selected theme is saved in `config.json`.
- **Persistent chat view:** Conversation messages and unfinished questions remain available when navigating between pages or switching themes during generation.
- **Readable answer styling:** Distinct speaker labels, answer text, and headings, with source details in a separate viewer.
- **Document extraction:** Selectable-text PDFs, scanned PDFs (PDFium rendering + Tesseract OCR), DOCX paragraphs and tables, TXT, Markdown, and common image formats.
- **Optional document classification:** Word/bigram TF-IDF + Logistic Regression, with evaluation metrics when the dataset permits. Classification is independent of OCR and RAG.
- **Optional local RAG:** ChromaDB vector storage with Ollama embeddings and chat generation.
- **Hybrid retrieval:** Semantic retrieval candidates are reranked using lexical matching and reciprocal-rank fusion.
- **Evidence-aware answers:** Relevant document passages are prioritized, weak matches are filtered, and supported claims are requested with source citations.
- **General-knowledge fallback:** When no relevant document passages are found, answers use general knowledge and are explicitly labelled as not coming from indexed documents.
- **Explain action:** Separates document-based explanation from additional general context.
- **View sources:** Inspect supporting excerpts, filenames, page numbers, and chunk IDs in a separate viewer.
- **Background processing:** OCR, classifier training, and indexing run outside the GUI thread to keep the interface responsive.

## Requirements

- Windows 10/11
- Python 3.10+
- Tesseract OCR installed separately for image and scanned-PDF OCR.
- Ollama installed and running for optional RAG.

## Start the application

1. Extract the project ZIP into a normal folder.
2. Double-click `START.bat`.
3. On first launch, the application installs its core Python dependencies.
4. Open **Documents → Add files** to import documents.
5. Choose **Process all** to extract text.
6. Open **Ask documents → Index / update knowledge** to index documents before asking questions.

Classification is optional and disabled by default. Set `auto_classify` to `true` in `config.json` if you want the trained classifier to label documents during processing.

If Tesseract is not available on PATH, set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe`.

OCR failures are reported as processing errors and are not inserted into document text. The known standalone `Scan to Download` watermark is filtered during extraction.

## Optional RAG setup

Install Ollama and start the Ollama service.

Pull the recommended models:

```powershell
ollama pull nomic-embed-text
ollama pull qwen2.5:1.5b
```

Then double-click `INSTALL_RAG.bat`.

Make sure the model names in `config.json` match the models installed in Ollama:

- `embedding_model`: `nomic-embed-text`
- `chat_model`: `qwen2.5:1.5b`

The project stores its ChromaDB data in its own `rag_db` folder.

## Using Ask documents

### Send

Send uses hybrid behavior:

- When relevant indexed passages are found, the answer prioritizes document evidence and includes source citations.
- When the passages do not fully answer the question, the model may supplement the answer with clearly labelled general context.
- When no relevant passages are found, the answer uses general knowledge and clearly states that it is not from the indexed documents.

### Explain

Explain provides two sections:

1. `DOCUMENT-BASED EXPLANATION`
2. `EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)`

This separates information supported by indexed documents from additional general knowledge.

### View sources

Use **View sources** to inspect the supporting excerpts, filenames, page numbers, and chunk IDs separately from the chat response.

Always compare important claims with the original document.

RAG grounding improves answer relevance but does not guarantee correctness. Local language models can still make mistakes, so verify important information against the displayed evidence.

## Classifier notes

The included CSV is a small demonstration dataset with 36 examples across three categories.

Cross-validation provides a more informative evaluation than a single tiny holdout, but scores will remain unstable on such a small dataset.

Add varied, representative examples to `data/training/training_data.csv` and retrain before relying on the predicted categories.

The probability threshold is a review heuristic, not a guarantee of correctness. Automatic classification is disabled by default (`auto_classify: false`) so document extraction does not depend on the classifier.

## OCR model evaluation

Tesseract remains the default OCR engine in this build. Alternative OCR engines have not yet been integrated.

See [OCR_MODEL_EVALUATION.md](OCR_MODEL_EVALUATION.md) for the candidate comparison and the reasoning behind benchmarking a lightweight PaddleOCR model before considering PaddleOCR-VL.

## Supported formats

| Format | Capability |
|---|---|
| PDF | Extracts selectable text; scanned/image-only pages are rendered and OCR-processed |
| DOCX | Extracts paragraphs and table cells |
| TXT / MD | Reads text directly |
| PNG / JPG / JPEG / TIFF / BMP / WEBP | OCR of visible text with Tesseract |

OCR can misread low-quality, rotated, or faint scans. Check extracted text against the original.

## Testing

The current development version has passed **14 automated tests** covering RAG functionality and related behavior.

The application has also been manually tested for document processing, indexing, chat responses, Explain mode, source viewing, and GUI interaction.

## Data and privacy

- Files copied through the GUI are stored under `data/input`.
- Extracted text and reports are stored under `output`.
- RAG embeddings are stored under `rag_db`.
- Ollama inference uses the configured local models.

Do not assume every optional dependency or external service is offline without checking its configuration.

Do not publish private documents, extracted text, personal training data, or the local RAG database to a public repository.

## Project layout

```text
DocuMind_AI_Windows/
├── START.bat
├── INSTALL_RAG.bat
├── main.py
├── app/
│   └── gui.py
├── src/
│   ├── ocr_engine.py
│   ├── pipeline.py
│   ├── classifier.py
│   ├── rag_engine.py
│   └── utils.py
├── data/
│   └── training/
├── models/
├── output/
└── rag_db/
```

## OCR note for scanned PDFs

Selectable-text PDF pages can still be indexed when Tesseract is unavailable.

Scanned/image-only pages require Tesseract OCR. If it is missing, DocuMind reports the affected page numbers and indexes readable pages rather than rejecting the entire PDF.

To OCR every scanned page, install Tesseract for Windows and set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe`, commonly:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

Then run **Index / update knowledge** again.

## Known limitations

- OCR accuracy depends on scan quality, orientation, contrast, and document layout.
- Complex mathematical notation and some table layouts may not preserve their original formatting during extraction.
- RAG answers can still contain inaccuracies, even when source passages are provided.
- Classification quality depends heavily on the size and representativeness of the training dataset.
- Alternative OCR engines have not yet been integrated.

## License

Copyright (c) 2026 Vishesh Gupta

This project is licensed under the MIT License.  
See the [LICENSE](LICENSE) file for details.
