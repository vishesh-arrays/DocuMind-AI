from pathlib import Path
import hashlib
import re
import time
from collections import Counter

import chromadb
import ollama

from src.utils import load_config, project_path, get_logger
from src.ocr_engine import extract_document, SUPPORTED_EXTENSIONS

SUPPORTED = SUPPORTED_EXTENSIONS
PLACEHOLDER_NAMES = {"put_your_files_here.txt"}
STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "what", "when",
    "where", "which", "who", "why", "how", "does", "did", "are", "was",
    "were", "have", "has", "had", "you", "your", "about", "into", "their", "is", "am", "be", "the",
    "they", "them", "can", "could", "would", "should", "not", "but", "all"
}


def read_document(path, include_warnings=False):
    extracted = extract_document(Path(path), include_warnings=include_warnings)
    if include_warnings:
        text, _, warnings = extracted
        return text, warnings
    text, _ = extracted
    return text


def split_into_chunks(text, chunk_size=1200, overlap=160):
    """Split within page boundaries and repeat page labels on every chunk."""
    if chunk_size < 100 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Use chunk_size >= 100 and 0 <= overlap < chunk_size.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return []

    # Keep each PDF page separate, and retain its label on every resulting chunk.
    segments = re.split(r"(?m)(?=^\[Page\s+\d+[^\]]*\]\s*$)", text)
    chunks = []
    for segment in segments:
        lines = segment.splitlines()
        page_label = ""
        if lines and re.match(r"^\[Page\s+\d+[^\]]*\]$", lines[0].strip()):
            page_label = lines[0].strip()
            segment = "\n".join(lines[1:]).strip()

        prefix = f"{page_label}\n" if page_label else ""
        budget = chunk_size - len(prefix)
        if budget < 50:
            prefix, budget = "", chunk_size

        paragraphs = [p.strip() for p in re.split(r"\n+", segment) if p.strip()]
        current = ""

        def flush():
            nonlocal current
            if current.strip():
                chunks.append(prefix + current.strip())
            current = ""

        for paragraph in paragraphs:
            # Preserve headings as context by keeping them with the next sentence.
            sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[])|(?<=\n)", paragraph)
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue
                if len(sentence) > budget:
                    flush()
                    step = max(1, budget - overlap)
                    for offset in range(0, len(sentence), step):
                        chunks.append(prefix + sentence[offset:offset + budget])
                    continue

                candidate = f"{current}\n{sentence}".strip() if current else sentence
                if len(candidate) <= budget:
                    current = candidate
                else:
                    previous = current
                    flush()
                    carry_length = min(overlap, max(0, budget - len(sentence) - 1))
                    carry = previous[-carry_length:] if carry_length and previous else ""
                    current = f"{carry} {sentence}".strip() if carry else sentence
        flush()

    return [chunk for chunk in chunks if chunk]


def get_collection():
    config = load_config()["rag"]
    db_path = project_path(config["db_dir"])
    db_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(db_path))
    return client.get_or_create_collection(name=config["collection_name"])


def embed_batch(texts, model_name):
    """Embed a batch in one Ollama request; fallback for older client APIs."""
    if not texts:
        return []
    try:
        response = ollama.embed(model=model_name, input=texts)
        vectors = response.get("embeddings") if isinstance(response, dict) else getattr(response, "embeddings", None)
        if vectors and len(vectors) == len(texts):
            return vectors
    except (AttributeError, TypeError, KeyError):
        pass
    return [ollama.embeddings(model=model_name, prompt=text)["embedding"] for text in texts]


def remove_indexed_sources(sources):
    if not sources:
        return 0
    collection = get_collection()
    removed = 0
    for source in sources:
        existing = collection.get(where={"source": str(source)}, include=[])
        ids = existing.get("ids", [])
        if ids:
            collection.delete(ids=ids)
            removed += len(ids)
    return removed


def index_documents():
    full_config = load_config()
    config = full_config["rag"]
    input_dir = project_path(full_config["input_dir"])

    # Never delete indexed data if the input directory is missing.
    if not input_dir.is_dir():
        raise FileNotFoundError(
            f"Input directory does not exist: {input_dir}"
        )

    collection = get_collection()
    files = sorted(
        p for p in input_dir.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED
        and p.name.lower() not in PLACEHOLDER_NAMES
    )

    # Stale-source cleanup is opt-in to protect previously indexed documents.
    removed_stale = 0
    if config.get("remove_stale_sources", False):
        existing = collection.get(include=["metadatas"])
        existing_sources = {
            str(item.get("source"))
            for item in (existing.get("metadatas") or [])
            if isinstance(item, dict) and item.get("source")
        }

        current_sources = {
            str(path.relative_to(input_dir)) for path in files
        }

        stale_sources = sorted(existing_sources - current_sources)
        removed_stale = remove_indexed_sources(stale_sources)
    if not files:
        messages = [f"No supported documents found in {input_dir}."]
        if removed_stale:
            messages.append(
                f"Removed {removed_stale} stale chunk(s) from deleted source files."
            )
        return {
            "indexed_files": 0,
            "chunks": 0,
            "removed_stale_chunks": removed_stale,
            "messages": messages,
        }

    chunk_size = int(config.get("chunk_size", 1200))
    overlap = int(config.get("chunk_overlap", 160))
    batch_size = max(1, int(config.get("embedding_batch_size", 8)))
    embed_model = config["embedding_model"]
    logger, total, indexed_files, messages = get_logger(), 0, 0, []

    for path in files:
        source = str(path.relative_to(input_dir))
        try:
            try:
                text, extraction_warnings = read_document(path, include_warnings=True)
                text = text.strip()
            except Exception as extraction_error:
                # Do not leave previously indexed OCR error strings searchable after extraction fails.
                collection.delete(where={"source": source})
                raise extraction_error
            chunks = split_into_chunks(text, chunk_size, overlap)
            if not chunks:
                collection.delete(where={"source": source})
                messages.append(f"Skipped (no extractable text): {path.name}; removed stale indexed chunks.")
                continue

            ids, metadatas = [], []
            for number, chunk in enumerate(chunks, start=1):
                digest = hashlib.sha256(f"{source}|{number}|{chunk}".encode("utf-8")).hexdigest()
                ids.append(digest)
                page_match = re.search(r"\[Page\s+(\d+)", chunk, flags=re.IGNORECASE)
                metadata = {"source": source, "chunk": number}
                if page_match:
                    metadata["page"] = int(page_match.group(1))
                metadatas.append(metadata)

            vectors = []
            for start in range(0, len(chunks), batch_size):
                vectors.extend(embed_batch(chunks[start:start + batch_size], embed_model))

            # Replace a source only after every chunk has embedded successfully.
            collection.delete(where={"source": source})
            for start in range(0, len(chunks), batch_size):
                end = start + batch_size
                collection.upsert(ids=ids[start:end], documents=chunks[start:end],
                                  metadatas=metadatas[start:end],
                                  embeddings=vectors[start:end])
            total += len(chunks)
            indexed_files += 1
            messages.append(f"Indexed {len(chunks)} chunks: {source}")
            for warning in extraction_warnings:
                messages.append(f"PARTIAL OCR WARNING ({source}): {warning}")
        except Exception as exc:
            logger.exception("RAG indexing failed for %s", path)
            messages.append(f"Could not index {path.name}: {exc}")

    if removed_stale:
        messages.append(
            f"Removed {removed_stale} stale chunk(s) from deleted source files."
        )

    return {
        "indexed_files": indexed_files,
        "chunks": total,
        "removed_stale_chunks": removed_stale,
        "messages": messages,
        "database": str(project_path(config["db_dir"]))
    }


def _terms(text):
    return [word for word in re.findall(r"[a-z0-9]{2,}", text.lower())
            if word not in STOP_WORDS]


def _hybrid_rank(question, docs, distances, semantic_fallback_distance=0.78):
    """Rank candidates and reject weak matches before they reach the LLM.

    Lexical coverage is the primary guard against unrelated passages. A very
    close semantic match is retained as a fallback for paraphrases/synonyms.
    """
    q_terms = set(_terms(question))
    lexical_scores, coverage_scores = [], []
    for doc in docs:
        counts = Counter(_terms(doc))
        matched = sum(1 for term in q_terms if counts.get(term, 0))
        coverage = matched / max(1, len(q_terms))
        lexical_scores.append(matched + sum(min(counts[t], 2) * 0.15 for t in q_terms if t in counts))
        coverage_scores.append(coverage)

    semantic_order = sorted(range(len(docs)), key=lambda i: float(distances[i]))
    lexical_order = sorted(range(len(docs)), key=lambda i: lexical_scores[i], reverse=True)
    semantic_rank = {idx: rank + 1 for rank, idx in enumerate(semantic_order)}
    lexical_rank = {idx: rank + 1 for rank, idx in enumerate(lexical_order)}

    fused = []
    for idx in range(len(docs)):
        distance = float(distances[idx])
        # For ordinary questions, require a meaningful overlap with content
        # words, unless the semantic distance is exceptionally close.
        if q_terms and coverage_scores[idx] < 0.34 and distance > semantic_fallback_distance:
            continue
        lexical_boost = 3 / (60 + lexical_rank[idx]) if lexical_scores[idx] > 0 else 0
        score = 1 / (60 + semantic_rank[idx]) + lexical_boost
        fused.append((score, idx, lexical_scores[idx]))
    return sorted(fused, reverse=True)


def _source_excerpt(question, text, max_chars=620):
    """Return a compact evidence excerpt centred on question terms."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    if len(text) <= max_chars:
        return text
    terms = _terms(question)
    lower = text.lower()
    positions = [lower.find(term.lower()) for term in terms if lower.find(term.lower()) >= 0]
    if positions:
        centre = min(positions)
        start = max(0, centre - max_chars // 4)
    else:
        start = 0
    end = min(len(text), start + max_chars)
    excerpt = text[start:end]
    if start:
        excerpt = "…" + excerpt
    if end < len(text):
        excerpt += "…"
    return excerpt


def _clean_model_answer(value):
    """Remove explicit Qwen thinking wrappers and reject visible planning text."""
    answer = str(value or "").strip()
    if not answer:
        return ""
    # When Ollama embeds a Qwen thinking block in content, retain only text
    # after its closing marker. Never expose the block itself in the UI.
    if "</think>" in answer:
        answer = answer.rsplit("</think>", 1)[-1].strip()
    elif re.search(r"<think>", answer, flags=re.IGNORECASE):
        return ""  # An unclosed thinking block is not safe to display.
    answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.IGNORECASE | re.DOTALL).strip()
    answer = re.sub(r"</?think>", "", answer, flags=re.IGNORECASE).strip()
    if not answer:
        return ""
    meta_patterns = (
        r"^(hmm\b|the user (is asking|asks)|i need to (answer|consider|analyze)|"
        r"let me (think|analyze)|we need to (answer|check)|first[, ]+i|"
        r"looking at the (passages|context)|the passages (say|show)|"
        r"i should (answer|consider|check)|let's (think|reason)|"
        r"we need to (look|check|consider|answer)|okay[, ]+so[, ]+the user|"
        r"based on the (provided )?(passages|context),? i)"
    )
    if re.search(meta_patterns, answer, flags=re.IGNORECASE):
        return ""
    # Reject obvious unfinished endings so the caller can retry instead of
    # displaying a cut-off fragment as if it were a completed answer.
    if re.search(r"\b(the|a|an|because|therefore|and|or|but|to|of|for|with)$", answer, re.I):
        return ""
    return answer


def _response_field(response, field, default=None):
    """Read an Ollama response field from either dict or typed-client output."""
    if isinstance(response, dict):
        return response.get(field, default)
    return getattr(response, field, default)


def _response_message(response):
    """Return the message payload across Ollama Python client response types."""
    message = _response_field(response, "message", {}) or {}
    if isinstance(message, dict):
        return str(message.get("content") or ""), str(message.get("thinking") or "").strip()
    return (str(getattr(message, "content", "") or ""),
            str(getattr(message, "thinking", "") or "").strip())


def _generation_was_truncated(response):
    """Use Ollama's completion metadata rather than guessing from answer length."""
    if _response_field(response, "done", True) is False:
        return True
    reason = str(_response_field(response, "done_reason", "") or "").strip().lower()
    return reason in {"length", "max_tokens", "max token", "token_limit"}



def _chat_with_retry(model, messages, initial_tokens, retry_tokens):
    """Generate once, then retry with a larger budget only for empty/truncated output."""

    logger = get_logger()

    def generate(token_budget, attempt):
        options = {"temperature": 0.1, "num_predict": token_budget}
        start = time.perf_counter()

        try:
            response = ollama.chat(
                model=model,
                messages=messages,
                options=options,
                think=False,
            )
        except TypeError:
            response = ollama.chat(
                model=model,
                messages=messages,
                options=options,
            )

        elapsed = time.perf_counter() - start
        raw, _ = _response_message(response)

        logger.info(
            "OLLAMA GENERATION | attempt=%s | budget=%d | "
            "seconds=%.2f | prompt_tokens=%s | generated_tokens=%s | "
            "done_reason=%s | response_chars=%d",
            attempt,
            token_budget,
            elapsed,
            _response_field(response, "prompt_eval_count", "?"),
            _response_field(response, "eval_count", "?"),
            _response_field(response, "done_reason", "?"),
            len(raw),
        )

        return response

    first = generate(initial_tokens, 1)
    raw, thinking = _response_message(first)
    answer = _clean_model_answer(raw)

    if answer and not _generation_was_truncated(first):
        return answer, thinking, False

    retry = generate(retry_tokens, 2)
    retry_raw, retry_thinking = _response_message(retry)
    retry_answer = _clean_model_answer(retry_raw)
    truncated = _generation_was_truncated(retry)

    if retry_answer and not truncated:
        return retry_answer, retry_thinking or thinking, False

    if retry_answer and truncated:
        return retry_answer, retry_thinking or thinking, True

    return "", retry_thinking or thinking, (
        truncated or _generation_was_truncated(first)
    )

def answer_question(question, explain=False):
    """Answer from indexed passages; explain mode labels outside knowledge separately."""
    question = str(question).strip()
    if not question:
        raise ValueError("Enter a question first.")

    total_start = time.perf_counter()
    logger = get_logger()


    config = load_config()["rag"]
    collection = get_collection()
    count = collection.count()

    top_k = max(1, int(config.get("top_k", 3)))

    docs, metas, distances = [], [], []
    candidate_k = 0
    embedding_ms = retrieval_ms = ranking_ms = 0.0

    # 1. Retrieve passages only when the collection contains documents.
    if count > 0:
        embedding_start = time.perf_counter()
        query_embedding = embed_batch(
            [question], config["embedding_model"]
        )[0]
        embedding_ms = (time.perf_counter() - embedding_start) * 1000

        candidate_k = min(count, max(top_k * 4, 12))

        retrieval_start = time.perf_counter()
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=candidate_k,
            include=["documents", "metadatas", "distances"],
        )
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000

        docs = result.get("documents", [[]])[0] or []
        metas = result.get("metadatas", [[]])[0] or []
        distances = result.get("distances", [[]])[0] or []

    # 2. Rank and filter relevant passages.
    ranking_start = time.perf_counter()

    ranked = _hybrid_rank(
        question,
        docs,
        distances,
        semantic_fallback_distance=float(
            config.get("semantic_fallback_distance", 0.78)
        ),
    )[:top_k] if docs else []

    ranking_ms = (time.perf_counter() - ranking_start) * 1000

    # Empty or irrelevant retrieval is handled by general-knowledge mode.
    has_evidence = bool(ranked)



    # 4. Context and source preparation
    context_start = time.perf_counter()
    context_parts, sources = [], []

    for _, idx, lexical_score in ranked:
        doc, metadata, distance = docs[idx], metas[idx], distances[idx]
        source = metadata.get("source", "unknown")
        chunk = metadata.get("chunk", "?")
        page = metadata.get("page")

        citation = f"{source} · chunk {chunk}"
        if page:
            citation += f" · page {page}"

        context_parts.append(f"[{citation}]\n{doc}")
        sources.append({
            "source": source,
            "chunk": chunk,
            "page": page,
            "text": doc,
            "excerpt": _source_excerpt(question, doc),
            "distance": float(distance),
            "lexical_matches": int(lexical_score),
        })

    context = "\n\n".join(context_parts)
    context_ms = (time.perf_counter() - context_start) * 1000


    
    if explain:
        if has_evidence:
            system_prompt = (
                "You are DocuMind AI. Give a focused explanation of "
                "the exact question. Return only the document-based "
                "explanation content, without headings. Use only the "
                "supplied relevant passages and cite supported claims "
                "as [filename · chunk N]. If the passages do not cover "
                "something, say so. Do not add general knowledge. "
                "Be concise."
            )
        else:
            system_prompt = (
                "You are DocuMind AI. No relevant indexed document "
                "passages were found. Return only a concise general "
                "knowledge answer without headings. Never imply that "
                "your answer came from indexed documents."
            )
    else:
        if has_evidence:
            system_prompt = (
                "You are DocuMind AI, a concise hybrid assistant. "
                "Answer only what the user asked. Use relevant supplied "
                "document passages for supported claims and cite them "
                "as [filename · chunk N]. If the passages do not fully "
                "answer the question, supplement with general knowledge "
                "and clearly label it 'General context (not from the "
                "indexed documents)'. Never invent document evidence. "
                "Do not add unnecessary background or examples. "
                "Keep narrow answers to one or two short sentences."
            )
        else:
            system_prompt = (
                "You are DocuMind AI. No relevant indexed document "
                "passages were found. You MUST begin your answer with: "
                "'General knowledge (not from the indexed documents):' "
                "Then answer the question accurately in one or two "
                "short sentences. Never imply that the answer came "
                "from indexed documents."
            )



    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"RETRIEVED DOCUMENT PASSAGES:\n{context}\n\n"
                f"QUESTION:\n{question}\n\n"
                "Return the final answer only. Do not output a reasoning trace. "
                "Answer briefly and do not add unsupported details."
            ),
        },
    ]

    initial_tokens = 512 if explain else 384
    retry_tokens = 1024 if explain else 768

    # 5. Ollama generation
    generation_start = time.perf_counter()
    answer, thinking, still_truncated = _chat_with_retry(
        config["chat_model"],
        messages,
        initial_tokens,
        retry_tokens,
    )
    generation_ms = (time.perf_counter() - generation_start) * 1000

    if not answer:
        detail = (
            " The model returned a thinking trace but no final text."
            if thinking else ""
        )
        raise RuntimeError(
            f"Ollama model '{config['chat_model']}' returned no usable final answer "
            f"after a retry.{detail} Try again, or check that the selected Ollama "
            "model is responding correctly."
        )

    if still_truncated:
        raise RuntimeError(
            f"Ollama model '{config['chat_model']}' reached its output limit twice. "
            "The incomplete answer was withheld rather than shown as complete. "
            "Try a shorter question or request a shorter explanation."
        )

        # Enforce reliable source labeling and Explain-mode structure.
    if explain:
        if has_evidence:
            answer = (
                "DOCUMENT-BASED EXPLANATION\n"
                + answer.strip()
                + "\n\n"
                "EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)\n"
                "No additional general context was added."
            )
        else:
            answer = (
                "DOCUMENT-BASED EXPLANATION\n"
                "The indexed documents do not contain relevant "
                "information about this question.\n\n"
                "EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)\n"
                + answer.strip()
            )

    elif not has_evidence:
        answer = (
            "General knowledge (not from the indexed documents): "
            + answer.strip()
        )
    # 6. Total timing and performance log
    total_ms = (time.perf_counter() - total_start) * 1000

    logger.info(
        "RAG PERFORMANCE | model=%s | mode=%s | candidates=%d | retrieved=%d | "
        "selected=%d | embedding=%.1fms | retrieval=%.1fms | ranking=%.1fms | "
        "context=%.1fms | generation=%.1fms | total=%.1fms",
        config["chat_model"],
        "explain" if explain else "grounded",
        candidate_k,
        len(docs),
        len(ranked),
        embedding_ms,
        retrieval_ms,
        ranking_ms,
        context_ms,
        generation_ms,
        total_ms,
    )

    return {
        "answer": answer,
        "sources": sources,
        "mode": "explain" if explain else "grounded",
    }

def chat_loop():
    print("\nDocuMind RAG assistant - type 'exit' to return.")
    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            try:
                result = answer_question(question)
                print("\nAnswer:\n" + result["answer"])
                print("\nSources:")
                for source in result["sources"]:
                    print(f" - {source['source']} (chunk {source['chunk']})")
            except Exception as exc:
                print(f"RAG error: {exc}")
