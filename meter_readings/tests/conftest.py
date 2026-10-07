from pathlib import Path
import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture
def sample_file_path():
    return FIXTURES_DIR / "D0010_sample.txt"