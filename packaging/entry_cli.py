# -*- coding: utf-8 -*-
"""PyInstaller entry point for the console build."""

import sys

from cc_switch.cli import main

if __name__ == "__main__":
    sys.exit(main())