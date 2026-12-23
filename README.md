<!--
  DocuMind AI
  README: modernized presentation; existing project capabilities and setup details retained.
-->

<div align="center">

# DocuMind AI

### Your documents. Your knowledge.

**A local-first document intelligence workspace for extracting, organizing, and exploring information with OCR, machine learning, and Retrieval-Augmented Generation (RAG).**

<p>
  <img src="https://img.shields.io/badge/Platform-Windows-6477D9?style=flat-square" alt="Platform: Windows">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/License-MIT-8A9BFF?style=flat-square" alt="MIT License">
  <img src="https://img.shields.io/badge/AI-Local--first-667085?style=flat-square" alt="Local-first AI">
</p>

[Features](#-features) · [Getting started](#-getting-started) · [RAG setup](#-optional-rag-setup) · [How it works](#-using-ask-documents) · [Limitations](#-known-limitations)

</div>

---

## Overview

DocuMind AI is a **Windows desktop application** that brings document processing and local AI-powered knowledge retrieval into one workspace.

It combines document extraction, OCR, optional machine-learning classification, and hybrid RAG to help you turn files into searchable information and ask questions about your indexed documents using a locally hosted language model.

The project is designed around a local-first workflow: your documents, extracted text, vector database, and configured Ollama inference are managed on your machine. Review the [Data and privacy](#-data-and-privacy) notes for details and configuration caveats.

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### Document workspace
- Desktop GUI for adding and processing documents.
- Dark and light themes, with the selected theme saved in `config.json`.
- Persistent chat view: messages and unfinished questions remain available when navigating pages or switching themes during generation.
- Background OCR, classifier training, and indexing keep the GUI responsive.

</td>
<td width="50%" valign="top">

### Extraction and classification
- Selectable-text PDF extraction.
- Scanned-PDF extraction using PDFium rendering and Tesseract OCR.
- DOCX paragraphs and table cells, TXT, Markdown, and common image formats.
- Optional word/bigram TF-IDF + Logistic Regression classifier, independent of OCR and RAG.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Local knowledge retrieval
- Optional ChromaDB vector storage.
- Ollama embeddings and chat generation.
- Hybrid retrieval: semantic candidates reranked with lexical matching and reciprocal-rank fusion.
- Weak-match filtering and evidence-aware answer generation.

</td>
<td width="50%" valign="top">

### Evidence-aware chat
- **Send** prioritizes relevant document passages and can label additional general context.
- **Explain** separates document-based explanation from general context.
- **View sources** opens supporting excerpts, filenames, page numbers, and chunk IDs separately from the chat response.
- Readable answer styling with distinct speaker labels, answer text, and headings.

</td>
</tr>
</table>

> **Important:** When no relevant indexed passages are found, answers use general knowledge and are explicitly labelled as not coming from the indexed documents. RAG grounding improves relevance but does not guarantee correctness.

## 🚀 Getting started

### Requirements

- Windows 10 or Windows 11
- Python 3.10+
- Tesseract OCR installed separately for image and scanned-PDF OCR
- Ollama installed and running for optional RAG

### Start the application

1. Download or extract the project ZIP into a normal folder.
2. Double-click `START.bat`.
3. On first launch, the application installs its core Python dependencies.
4. Open **Documents → Add files** to import documents.
5. Choose **Process all** to extract text.
6. Open **Ask documents → Index / update knowledge** to index documents before asking questions.

**Optional classifier:** Classification is disabled by default. Set `auto_classify` to `true` in `config.json` if you want the trained classifier to label documents during processing.

**Tesseract configuration:** If Tesseract is not available on PATH, set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe`.

OCR failures are reported as processing errors and are not inserted into document text. The known standalone `Scan to Download` watermark is filtered during extraction.

## 🧠 Optional RAG setup

RAG is optional. To enable local document question-answering:

1. Install [Ollama](https://ollama.com/) and start the Ollama service.
2. Pull the recommended models:

```powershell
ollama pull nomic-embed-text
ollama pull qwen2.5:1.5b
```

3. Double-click `INSTALL_RAG.bat`.
4. Make sure the model names in `config.json` match the models installed in Ollama:

| Configuration key | Recommended model |
|---|---|
| `embedding_model` | `nomic-embed-text` |
| `chat_model` | `qwen2.5:1.5b` |

The project stores its ChromaDB data in its own `rag_db` folder.

## 💬 Using Ask documents

### Send

Send uses hybrid behavior:

- When relevant indexed passages are found, the answer prioritizes document evidence and includes source citations.
- When passages do not fully answer the question, the model may supplement the answer with clearly labelled general context.
- When no relevant passages are found, the answer uses general knowledge and clearly states that it is not from the indexed documents.

### Explain

Explain provides two distinct sections:

1. `DOCUMENT-BASED EXPLANATION`
2. `EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)`

This separates information supported by indexed documents from additional general knowledge.

### View sources

Use **View sources** to inspect supporting excerpts, filenames, page numbers, and chunk IDs separately from the chat response.

Always compare important claims with the original document. Local language models can still make mistakes, even when source passages are provided.

## 🧩 How the workflow fits together

The following is a high-level view of the documented application workflow:

```mermaid
flowchart TD
    A[Add documents] --> B[Document extraction]
    B --> C{Document type}
    C -->|Selectable PDF / DOCX / TXT / MD| D[Text extraction]
    C -->|Scanned PDF / Image| E[Tesseract OCR]
    D --> F[Extracted text]
    E --> F
    F --> G[Optional classification]
    F --> H[Index documents]
    H --> I[ChromaDB]
    I --> J[Hybrid retrieval]
    J --> K[Ollama language model]
    K --> L[Answer with source context]
    L --> M[View sources]
```

Classification is optional and independent of OCR and RAG. The diagram is a conceptual overview, not a complete representation of every internal module.

## 🏷️ Classifier notes

The included CSV is a small demonstration dataset with **36 examples across three categories**.

- Cross-validation provides a more informative evaluation than a single tiny holdout, but scores remain unstable on such a small dataset.
- Add varied, representative examples to `data/training/training_data.csv` and retrain before relying on predicted categories.
- The probability threshold is a review heuristic, not a guarantee of correctness.
- Automatic classification is disabled by default (`auto_classify: false`), so document extraction does not depend on the classifier.

## 🔎 OCR model evaluation

Tesseract remains the default OCR engine in this build. Alternative OCR engines have not yet been integrated.

See [OCR_MODEL_EVALUATION.md](OCR_MODEL_EVALUATION.md) for the candidate comparison and the reasoning behind benchmarking a lightweight PaddleOCR model before considering PaddleOCR-VL.

## 📄 Supported formats

| Format | Capability |
|---|---|
| **PDF** | Extracts selectable text; scanned/image-only pages are rendered and OCR-processed |
| **DOCX** | Extracts paragraphs and table cells |
| **TXT / MD** | Reads text directly |
| **PNG / JPG / JPEG / TIFF / BMP / WEBP** | OCR of visible text with Tesseract |

OCR can misread low-quality, rotated, or faint scans. Check extracted text against the original.

## 🧪 Testing

The current development version has passed **14 automated tests** covering RAG functionality and related behavior.

The application has also been manually tested for document processing, indexing, chat responses, Explain mode, source viewing, and GUI interaction.

## 🔐 Data and privacy

- Files copied through the GUI are stored under `data/input`.
- Extracted text and reports are stored under `output`.
- RAG embeddings are stored under `rag_db`.
- Ollama inference uses the configured local models.

Do not assume every optional dependency or external service is offline without checking its configuration.

**Never publish private documents, extracted text, personal training data, or the local RAG database to a public repository.**

## 🗂️ Project layout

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

## 📝 OCR note for scanned PDFs

Selectable-text PDF pages can still be indexed when Tesseract is unavailable.

Scanned/image-only pages require Tesseract OCR. If it is missing, DocuMind reports the affected page numbers and indexes readable pages rather than rejecting the entire PDF.

To OCR every scanned page, install Tesseract for Windows and set `ocr.tesseract_cmd` in `config.json` to the full path of `tesseract.exe`, commonly:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

Then run **Index / update knowledge** again.

## ⚠️ Known limitations

- OCR accuracy depends on scan quality, orientation, contrast, and document layout.
- Complex mathematical notation and some table layouts may not preserve their original formatting during extraction.
- RAG answers can still contain inaccuracies, even when source passages are provided.
- Classification quality depends heavily on the size and representativeness of the training dataset.
- Alternative OCR engines have not yet been integrated.

## 📜 License

Copyright (c) 2026 Vishesh Gupta

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

<div align="center">

**Built to make your documents easier to understand and explore.**

</div>
