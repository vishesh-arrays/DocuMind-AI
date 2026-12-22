"""Focused tests for Ollama answer-completion handling (no local Ollama needed)."""
import sys
import types
import unittest
from unittest.mock import patch

# The generation helpers do not need a live ChromaDB/OCR installation.
sys.modules.setdefault("chromadb", types.ModuleType("chromadb"))
ollama_stub = types.ModuleType("ollama")
ollama_stub.chat = lambda **kwargs: None
sys.modules.setdefault("ollama", ollama_stub)
ocr_stub = types.ModuleType("src.ocr_engine")
ocr_stub.extract_document = lambda *args, **kwargs: ("", None)
ocr_stub.SUPPORTED_EXTENSIONS = set()
sys.modules.setdefault("src.ocr_engine", ocr_stub)

from src.rag_engine import _chat_with_retry, _generation_was_truncated


class GenerationHandlingTests(unittest.TestCase):
    def test_detects_ollama_length_stop(self):
        self.assertTrue(_generation_was_truncated({"done_reason": "length"}))
        self.assertFalse(_generation_was_truncated({"done_reason": "stop"}))

    def test_retries_with_larger_budget_after_truncation(self):
        responses = [
            {"message": {"content": "A partial answer"}, "done_reason": "length"},
            {"message": {"content": "A complete answer."}, "done_reason": "stop"},
        ]
        budgets = []

        def fake_chat(model, messages, options, think=False):
            budgets.append(options["num_predict"])
            return responses.pop(0)

        with patch("src.rag_engine.ollama.chat", side_effect=fake_chat):
            answer, _thinking, still_truncated = _chat_with_retry(
                "test-model", [], initial_tokens=384, retry_tokens=768
            )

        self.assertEqual(answer, "A complete answer.")
        self.assertFalse(still_truncated)
        self.assertEqual(budgets, [384, 768])

    def test_does_not_retry_a_normal_completed_answer(self):
        calls = []

        def fake_chat(model, messages, options, think=False):
            calls.append(options["num_predict"])
            return {"message": {"content": "A complete answer."}, "done_reason": "stop"}

        with patch("src.rag_engine.ollama.chat", side_effect=fake_chat):
            answer, _thinking, still_truncated = _chat_with_retry(
                "test-model", [], initial_tokens=384, retry_tokens=768
            )

        self.assertEqual(answer, "A complete answer.")
        self.assertFalse(still_truncated)
        self.assertEqual(calls, [384])

    def test_flags_response_still_truncated_after_retry(self):
        responses = [
            {"message": {"content": "First partial answer"}, "done_reason": "length"},
            {"message": {"content": "Second partial answer"}, "done_reason": "length"},
        ]

        with patch("src.rag_engine.ollama.chat", side_effect=lambda **kwargs: responses.pop(0)):
            answer, _thinking, still_truncated = _chat_with_retry(
                "test-model", [], initial_tokens=384, retry_tokens=768
            )

        self.assertEqual(answer, "Second partial answer")
        self.assertTrue(still_truncated)


if __name__ == "__main__":
    unittest.main()
