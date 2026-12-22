import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from src import rag_engine


class RagCoreTests(unittest.TestCase):

    def test_embed_uses_batch_response_object(self):
        response = types.SimpleNamespace(
            embeddings=[[1.0, 2.0], [3.0, 4.0]]
        )

        with patch.object(
            rag_engine.ollama, "embed", return_value=response, create=True
        ), patch.object(
            rag_engine.ollama, "embeddings", create=True
        ) as legacy:

            vectors = rag_engine.embed_batch(
                ["one", "two"], "test-embed"
            )

        self.assertEqual(vectors, response.embeddings)
        legacy.assert_not_called()

    def test_index_update_removes_chunks_for_deleted_sources(self):

        class StaleCollection:
            def __init__(self):
                self.deleted = []

            def get(self, where=None, include=None):
                if where:
                    return {"ids": ["old-1", "old-2"]}

                return {
                    "metadatas": [{"source": "removed.pdf"}]
                }

            def delete(self, ids=None, where=None):
                self.deleted.extend(ids or [])

        with tempfile.TemporaryDirectory() as folder:
            input_dir = Path(folder) / "data" / "input"
            input_dir.mkdir(parents=True)

            collection = StaleCollection()

            config = {
                "input_dir": "data/input",
                "rag": {
                    "db_dir": "rag_db",
                    "collection_name": "test",
                    "chunk_size": 1200,
                    "chunk_overlap": 160,
                    "embedding_batch_size": 8,
                    "embedding_model": "test-embed",
                    "remove_stale_sources": True,
                }
            }

            with patch.object(
                rag_engine, "load_config", return_value=config
            ), patch.object(
                rag_engine,
                "project_path",
                side_effect=lambda value: Path(folder) / value,
            ), patch.object(
                rag_engine, "get_collection", return_value=collection
            ):
                result = rag_engine.index_documents()

        self.assertEqual(result["removed_stale_chunks"], 2)
        self.assertEqual(collection.deleted, ["old-1", "old-2"])

    def test_missing_input_directory_does_not_delete_data(self):
        with tempfile.TemporaryDirectory() as folder:
            collection = types.SimpleNamespace(deleted=False)

            config = {
                "input_dir": "missing/input",
                "rag": {
                    "db_dir": "rag_db",
                    "collection_name": "test",
                },
            }

            with patch.object(
                rag_engine, "load_config", return_value=config
            ), patch.object(
                rag_engine,
                "project_path",
                side_effect=lambda value: Path(folder) / value,
            ), patch.object(
                rag_engine, "get_collection", return_value=collection
            ):
                with self.assertRaises(FileNotFoundError):
                    rag_engine.index_documents()

            self.assertFalse(collection.deleted)

    # ---------------- HYBRID RAG TESTS ----------------

    def _run_answer_question(self, explain=False, with_evidence=False):
        collection = types.SimpleNamespace()

        if with_evidence:
            collection.count = lambda: 1
            collection.query = lambda **kwargs: {
                "documents": [[
                    "Aggression is behavior intended to harm others."
                ]],
                "metadatas": [[{
                    "source": "notes.pdf",
                    "chunk": 1,
                    "page": 2,
                }]],
                "distances": [[0.2]],
            }
        else:
            collection.count = lambda: 0

        config = {
            "rag": {
                "chat_model": "test-model",
                "embedding_model": "test-embed",
                "top_k": 3,
                "semantic_fallback_distance": 0.78,
            }
        }

        with patch.object(
            rag_engine, "load_config", return_value=config
        ), patch.object(
            rag_engine, "get_collection", return_value=collection
        ), patch.object(
            rag_engine, "embed_batch", return_value=[[0.1, 0.2]]
        ), patch.object(
            rag_engine, "_chat_with_retry",
            return_value=("Test answer.", "", False)
        ), patch.object(
            rag_engine, "get_logger"
        ):
            return rag_engine.answer_question(
                "What is aggression?" if with_evidence
                else "What is the chemical symbol for gold?",
                explain=explain,
            )

    def test_relevant_evidence_returns_sources(self):
        result = self._run_answer_question(with_evidence=True)

        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["sources"][0]["source"], "notes.pdf")
        self.assertIn("Test answer.", result["answer"])

    def test_no_evidence_uses_general_knowledge_label(self):
        result = self._run_answer_question()

        self.assertEqual(result["sources"], [])
        self.assertTrue(
            result["answer"].startswith(
                "General knowledge (not from the indexed documents):"
            )
        )

    def test_explain_with_evidence_has_both_sections(self):
        result = self._run_answer_question(
            explain=True, with_evidence=True
        )

        self.assertIn("DOCUMENT-BASED EXPLANATION", result["answer"])
        self.assertIn(
            "EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)",
            result["answer"],
        )
        self.assertEqual(len(result["sources"]), 1)

    def test_explain_without_evidence_has_both_sections(self):
        result = self._run_answer_question(explain=True)

        self.assertIn("DOCUMENT-BASED EXPLANATION", result["answer"])
        self.assertIn(
            "The indexed documents do not contain relevant information",
            result["answer"],
        )
        self.assertIn(
            "EXTRA GENERAL CONTEXT (NOT FROM THE DOCUMENTS)",
            result["answer"],
        )
        self.assertEqual(result["sources"], [])

    def test_empty_collection_does_not_call_embedding(self):
        with patch.object(
            rag_engine, "embed_batch"
        ) as embed:
            self._run_answer_question()

        embed.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
