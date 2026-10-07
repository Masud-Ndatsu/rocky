"""End-to-end scaffolds for the types that need no network."""

import shutil
import subprocess

import pytest

from rocky import scaffold
from rocky.spec import Spec


def git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args], capture_output=True, text=True, check=False
    )


def assert_secrets_handled(path):
    assert git(path, "check-ignore", ".env").returncode == 0, ".env must be ignored"
    assert git(path, "check-ignore", ".env.local").returncode == 0
    assert git(path, "check-ignore", ".env.example").returncode != 0, ".env.example is tracked"
    tracked = git(path, "ls-files").stdout.split()
    assert ".env.example" in tracked and ".env" not in tracked
    assert git(path, "status", "--porcelain").stdout == "", "initial commit should be clean"


@pytest.mark.skipif(not shutil.which("go"), reason="go not installed")
def test_go_monolith():
    spec = Spec(name="t-go", category="experiments", stack="go", pg=True, redis=True)
    spec.validate()
    path = scaffold.create(spec)
    assert (path / "main.go").exists() and (path / "go.mod").exists()
    assert (path / "docker-compose.yaml").exists()
    assert_secrets_handled(path)


@pytest.mark.skipif(not shutil.which("uv"), reason="uv not installed")
def test_python_monolith_runs():
    spec = Spec(name="t-py", category="learning", stack="py")
    spec.validate()
    path = scaffold.create(spec)
    assert (path / "main.py").exists(), "uv init --no-package keeps a plain main.py"
    run = subprocess.run(
        ["uv", "run", "main.py"], cwd=path, capture_output=True, text=True, check=False
    )
    assert run.returncode == 0
    assert_secrets_handled(path)


@pytest.mark.skipif(not shutil.which("go"), reason="go not installed")
def test_go_microservices():
    spec = Spec(
        name="t-micro",
        category="experiments",
        arch="microservices",
        stack="go",
        services=["auth", "orders"],
        pg=True,
    )
    spec.validate()
    path = scaffold.create(spec)
    for svc in ("auth", "orders"):
        assert (path / "services" / svc / "Dockerfile").exists()
        assert (path / "services" / svc / "main.go").exists()
    assert "build: ./services/auth" in (path / "docker-compose.yaml").read_text()
    assert_secrets_handled(path)


def test_no_git(projects_root):
    # common files only: monolith go without git, no network needed
    if not shutil.which("go"):
        pytest.skip("go not installed")
    spec = Spec(name="t-nogit", stack="go", git=False)
    spec.validate()
    path = scaffold.create(spec)
    assert not (path / ".git").exists()
