"""Lanceur historique conservé pour les clients MCP existants."""

import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent / "src"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from projetmcp.servers import logs as _logs

if __name__ == "__main__":
    _logs.server.run(transport="stdio")
else:
    sys.modules[__name__] = _logs
