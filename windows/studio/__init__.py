"""In-process Windows backend. Share OpenGL first, then the portable scene code."""
from pathlib import Path

_root = Path(__file__).resolve().parents[2]
__path__.extend(str(_root / folder / 'studio') for folder in ('linux/lib', 'mac'))
