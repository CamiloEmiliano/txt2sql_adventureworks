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


class RouterImportTests(unittest.TestCase):
    def test_router_module_imports_and_classifies_intent(self):
        import router

        self.assertEqual(
            router.QueryRouterEngine.classify_intent(
                "Show me the top 10 departments by headcount."
            ),
            "ANALYTICS",
        )
        self.assertEqual(
            router.QueryRouterEngine.classify_intent("Hello, how are you?"),
            "GENERAL",
        )


if __name__ == "__main__":
    unittest.main()
