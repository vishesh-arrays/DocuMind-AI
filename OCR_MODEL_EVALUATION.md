# OCR model evaluation plan

## Current state

The application currently uses Tesseract for image and scanned-PDF OCR. Keep it as the fallback until an alternative passes the same test set. No PaddleOCR dependency is installed or required by this build.

## Candidates

| Candidate | Best fit | Current decision |
|---|---|---|
| Tesseract | Existing printed-text workflow and low-dependency fallback | Keep as default for now |
| PP-OCRv5 Mobile | Lightweight OCR pipeline; supports challenging text including handwriting | First model to benchmark |
| English PP-OCRv5 Mobile recognition model | English recognition; official documentation specifically notes improved handwritten-English recognition and spacing | High-priority candidate for English handwritten notes |
| PP-OCRv5 Server | Higher-accuracy candidate, but higher resource demand | Compare only if Mobile accuracy is insufficient |
| PaddleOCR-VL 0.9B | Complex document parsing, layout, tables, formulas and charts | Optional later experiment, not the default OCR replacement |
| Handwriting-specific CRNN/BiLSTM/CTC repository | Dedicated handwriting recognition | Inspect and benchmark when the user supplies the repository |

## Why PP-OCRv5 Mobile first

The official PaddleOCR documentation describes PP-OCRv5 as supporting complex handwriting scenarios. Its English mobile recognition model is specifically described as improving handwritten-English recognition and spacing. The mobile recognition model is listed at approximately 7.5 MB for the English model and 16 MB for the general mobile model. These are model file sizes, not total runtime RAM requirements.

Official references:

- https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5.html
- https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_recognition.html

## Why not immediately replace Tesseract with PaddleOCR-VL

PaddleOCR-VL 0.9B is a vision-language component within a larger document-parsing pipeline. The complete pipeline also uses layout analysis and merges element-level results. It is aimed at complex document parsing, including text, tables, formulas and charts; it is not simply a drop-in handwritten OCR function. Current official documentation lists x64 CPU support for the PaddlePaddle inference path, but deployment setup and runtime memory still need to be tested on this 8 GB Windows laptop. Some alternative serving backends require Docker/WSL and GPU support.

Official references:

- https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/PaddleOCR-VL.html
- https://www.paddleocr.ai/latest/en/version3.x/algorithm/PaddleOCR-VL/PaddleOCR-VL.html

## Benchmark protocol before integration

Use the same small, representative set for every candidate:

1. Clean printed English page.
2. Low-quality printed scan.
3. Neat handwritten English notes.
4. Average/connected handwritten English notes.
5. A page containing headings, bullets and columns.
6. A mixed PDF with selectable and scanned pages.

For each sample, keep a manually checked ground-truth transcription. Compare character error rate (CER), word error rate (WER), missing words, spacing, reading order, processing time and peak RAM. Do not choose a model from a single demo image or advertised benchmark alone.

## Safe integration design

- Keep the OCR engine behind a small provider interface.
- Preserve the original image and raw OCR output.
- Store corrected text separately from raw text.
- Never let an LLM silently invent or paraphrase missing words.
- Allow users to compare raw and corrected text.
- Keep Tesseract as a fallback if an optional model is unavailable.
- Do not make a large model a mandatory dependency for the Windows release.
