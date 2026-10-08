import pytest


@pytest.fixture(autouse=True)
def projects_root(tmp_path, monkeypatch):
    """Every test works in a scratch ~/projects and config, never the real ones."""
    root = tmp_path / "projects"
    root.mkdir()
    monkeypatch.setenv("PROJECTS_ROOT", str(root))
    monkeypatch.setenv("ROCKY_CONFIG", str(tmp_path / "config.toml"))
    return root
