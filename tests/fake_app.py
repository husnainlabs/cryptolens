"""DEV ONLY: run the real app against the synthetic test feed (for screenshots / offline demos of the UI)."""
import os, sys, tempfile, runpy
os.environ.setdefault("CRYPTOLENS_DATA_DIR", tempfile.mkdtemp(prefix="cl_ui_"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import fake_binance
fake_binance.install()
runpy.run_path(os.path.join(ROOT, "app.py"), run_name="__main__")
