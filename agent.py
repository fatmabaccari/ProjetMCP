"""Lanceur historique conservé pour compatibilité avec ``python agent.py``."""

import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent / "src"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from projetmcp.agent import cli as _cli

if __name__ == "__main__":
    _cli.main()
else:
    sys.modules[__name__] = _cli
