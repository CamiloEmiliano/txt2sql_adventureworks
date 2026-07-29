import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "txt2sql" / "adventure-works-postgres"))

os.environ.setdefault("POSTGRES_PWD", "test")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "Adventureworks")
os.environ.setdefault("POSTGRES_USER", "postgres")

import api_gateway


class GatewayPortTests(unittest.TestCase):
    def test_uses_env_port_when_provided(self):
        with patch.dict(os.environ, {"GATEWAY_PORT": "9001"}, clear=False):
            self.assertEqual(api_gateway.resolve_gateway_port(), 9001)

    def test_falls_back_to_next_port_when_requested_port_is_busy(self):
        with patch("api_gateway.is_port_available", side_effect=[False, True]):
            self.assertEqual(api_gateway.resolve_gateway_port(8000), 8001)


if __name__ == "__main__":
    unittest.main()
