#!/usr/bin/env python3
"""Entry point for CLI - bridges to documental CLI."""

import sys
from pathlib import Path

# Ensure vendor path is in sys.path
ROOT = Path(__file__).parent
VENDOR = ROOT / "vendor" / "document_engine" / "src"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from documental.cli import main

if __name__ == "__main__":
    main()