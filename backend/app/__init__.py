"""FoodSave Kuwait backend package."""
import sys
from pathlib import Path

_AI = str(Path(__file__).resolve().parents[2] / "ai-service")
if _AI not in sys.path:
    sys.path.insert(0, _AI)
