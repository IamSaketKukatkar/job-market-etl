import json
from pathlib import Path

import pytest

from job_market_etl import db

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def con():
    c = db.connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def fixture():
    return lambda name: json.loads((FIX / name).read_text())
