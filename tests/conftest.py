# -*- coding: utf-8 -*-
"""Общая настройка pytest: браузерные тесты не ходят в интернет (см. tools/hermetic_net.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

try:
    import hermetic_net
    hermetic_net.install()
except ImportError:         # нет playwright (системный python3) — браузерные тесты и так SKIP
    pass
