#!/usr/bin/env python3
"""
Entry point for running the IDOR tester as a module.
Allows running with: python -m src
"""

from .cli.handler import main

if __name__ == '__main__':
    import sys
    sys.exit(main())

