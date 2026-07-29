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

from router import QueryRouterEngine


class RouterClassificationTests(unittest.TestCase):
    def test_routes_employee_hiring_question_to_analytics(self):
        self.assertEqual(
            QueryRouterEngine.classify_intent(
                "Who are the employees that were hired last year?"
            ),
            "ANALYTICS",
        )


if __name__ == "__main__":
    unittest.main()
