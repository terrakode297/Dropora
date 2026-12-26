# -*- coding: utf-8 -*-
"""Writes installer/features.iss from filee_core/features.py."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

if __name__ == "__main__":
    from filee_core.features import setup_script
    with open(os.path.join(ROOT, "installer", "features.iss"), "w", encoding="utf-8", newline="\n") as out:
        out.write(setup_script())
