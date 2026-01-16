"""
FilmicImageConverter
Author: Bentebent

A professional image colorspace converter with terminal-inspired dark UI.

UPDATED: Per-file settings, multi-select, bulk edit, resolution scaling
"""

__version__ = '2.0.0'
__author__ = 'Bentebent'

from .gui import run_gui

__all__ = ['run_gui']
