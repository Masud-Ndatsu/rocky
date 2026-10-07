import pytest


@pytest.fixture(autouse=True)
def projects_root(tmp_path, monkeypatch):
    """Every test works in a scratch ~/projects, never the real one."""
    monkeypatch.setenv("PROJECTS_ROOT", str(tmp_path))
    return tmp_path
