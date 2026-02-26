"""
Pytest configuration. Set test DB path before any src imports so the API uses it.
"""
import os

# Must run before src.api or src.db are imported
_tests_dir = os.path.dirname(os.path.abspath(__file__))
_test_db_dir = os.path.join(_tests_dir, "tmp_db")
os.makedirs(_test_db_dir, exist_ok=True)
os.environ["LLM_OBS_DATA_DIR"] = _test_db_dir


def pytest_configure(config):
    """Ensure test DB dir exists."""
    os.makedirs(_test_db_dir, exist_ok=True)
