#!/usr/bin/env python3
"""
fsNote - PyQt6 Notepad++ 风格编辑器
支持 Windows / macOS / Linux
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import main

if __name__ == "__main__":
    main()
