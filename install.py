#!/usr/bin/env python3
"""Native Adaptive Engineering installer. Run `python3 install.py --help`."""
import sys

if sys.version_info < (3, 9):
    sys.exit("NAE requires Python 3.9 or newer.")

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nae_installer.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
