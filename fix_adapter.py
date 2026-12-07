with open('vendor/document_engine/src/documental/document_engine_adapter.py', 'r') as f:
    content = f.read()

# Replace the import section
old = '''from typing import Optional, List, Dict, Any, Callable, cast

import logging
import threading

logger = logging.getLogger(__name__)


from pathlib import Path'''

new = '''from typing import Optional, List, Dict, Any, Callable, cast

import logging
import sys
import threading
from pathlib import Path

# Importar operation_log desde tech_cyan
TECH_CYAN_SRC = Path(__file__).resolve().parents[2] / "src"
if str(TECH_CYAN_SRC) not in sys.path:
    sys.path.insert(0, str(TECH_CYAN_SRC))
from tech_cyan.logging_setup import operation_log

logger = logging.getLogger(__name__)'''

content = content.replace(old, new)

with open('vendor/document_engine/src/documental/document_engine_adapter.py', 'w') as f:
    f.write(content)

print('Fixed!')
