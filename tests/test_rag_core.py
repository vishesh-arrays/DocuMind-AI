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
            collection = types.SimpleNamespace(
                deleted=False
            )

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


if __name__ == "__main__":
    unittest.main(verbosity=2)