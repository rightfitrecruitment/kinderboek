"""Startpunt van het Production Lab.

    streamlit run app.py

Dit bestand doet zelf niets: het start de interface uit ``src/kinderboek/lab``.
"""

import sys
from pathlib import Path

# Zorgt dat het ook werkt als het pakket (nog) niet met `pip install -e .` is geïnstalleerd.
_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from kinderboek.lab.app import main  # noqa: E402

main()
