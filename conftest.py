import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from opsimpact.db import load_cases  # noqa: E402
from opsimpact.generate import generate_cases  # noqa: E402


@pytest.fixture(scope="session")
def cases():
    return generate_cases(seed=42)


@pytest.fixture()
def conn(cases):
    c = load_cases(cases)
    yield c
    c.close()
