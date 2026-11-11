"""Configuração comum dos testes: os módulos do sistema ficam em src/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
