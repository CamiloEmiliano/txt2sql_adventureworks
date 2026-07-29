import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "txt2sql" / "adventure-works-postgres"))

os.environ.setdefault("POSTGRES_PWD", "test")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "Adventureworks")
os.environ.setdefault("POSTGRES_USER", "postgres")

from enrichment import ContextEnrichmentEngine


class EnrichmentNormalizationTests(unittest.TestCase):
    def test_normalizes_common_sales_synonyms(self):
        query = "Top products by line amount and qty with YoY growth"
        normalized = ContextEnrichmentEngine.normalize_business_terms(query)

        self.assertIn("revenue", normalized.lower())
        self.assertIn("quantity", normalized.lower())
        self.assertIn("year over year", normalized.lower())

    def test_preserves_unrelated_queries(self):
        query = "List all departments in research"
        normalized = ContextEnrichmentEngine.normalize_business_terms(query)

        self.assertEqual(query, normalized)


if __name__ == "__main__":
    unittest.main()
