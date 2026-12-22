# DocuMind AI — Bug Tracker

Statuses:
- CONFIRMED: Reproducible problem.
- FIXED: A change has been implemented.
- VERIFY: Fix implemented but requires user testing.
- INVESTIGATE: Needs further analysis.
- DEFERRED: Intentionally postponed.

## RAG

| Issue | Status | Notes |
|---|---|---|
| Irrelevant chunks entering answers | VERIFY | Relevance filtering implemented. |
| Answers containing reasoning-style output | VERIFY | Qwen output cleanup implemented. |
| Incomplete generated answers | VERIFY | Ollama length-stop metadata is checked; retry uses a larger output budget; repeated truncation is withheld and reported. Requires Windows/Ollama testing. |
| Weak source attribution | VERIFY | Dedicated View Sources action added. |

## OCR

| Issue | Status | Notes |
|---|---|---|
| OCR word recognition errors | INVESTIGATE | Benchmark alternative OCR engines. |
| Scanned PDF extraction failures | VERIFY | Partial extraction handling implemented. |
| Watermarks contaminating extracted text | INVESTIGATE | Needs evaluation on test documents. |
| Handwriting recognition | INVESTIGATE | Separate model evaluation pending. |

## GUI and Pipeline

| Issue | Status | Notes |
|---|---|---|
| Classification interfering with extraction | VERIFY | Classification decoupled from pipeline. |
| Chat readability | INVESTIGATE | Continue UI typography improvements. |
| Dark/light theme consistency | VERIFY | Requires Windows testing. |

## Testing Requirements
Every fix should include:
1. Reproduction steps.
2. Expected behaviour.
3. Actual behaviour.
4. Test result.
5. Relevant commit reference.
