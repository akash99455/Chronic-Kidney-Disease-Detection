"""Root pytest configuration.

Ensures the project root (ckd_project/) is on sys.path so that `utils` and
`app` are importable regardless of how pytest is invoked. Run tests from the
ckd_project/ directory:  python -m pytest -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
