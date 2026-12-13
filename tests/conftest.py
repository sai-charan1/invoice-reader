from __future__ import annotations

from pathlib import Path

import pytest

from support.make_samples import make_all


@pytest.fixture(scope="session")
def samples(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return make_all(tmp_path_factory.mktemp("samples"))
