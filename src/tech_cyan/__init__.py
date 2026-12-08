"""Tech Cyan Desktop Advanced - Motor documental con búsqueda FTS5."""
from pathlib import Path

try:
    # Leer versión desde archivo VERSION en la raíz del proyecto
    version_file = Path(__file__).parent.parent.parent / 'VERSION'
    if version_file.exists():
        __version__ = version_file.read_text().strip()
    else:
        __version__ = '1.0.0'
except Exception:
    __version__ = '1.0.0'

__all__ = ['__version__']