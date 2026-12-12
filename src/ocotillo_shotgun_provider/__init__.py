"""Ocotillo library-path provider for the ShotGrid Scheme DSL.

This module deliberately has a distinct name from the Scheme library
``(ocotillo shotgun)`` so Ocotillo can load the SLD module rather than reuse
this Python provider as the Scheme library module.
"""

from pathlib import Path

LIBRARY_DIR = Path(__file__).resolve().parent / "scheme"
