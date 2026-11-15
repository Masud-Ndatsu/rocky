import subprocess

import pytest

from rocky import todos
from rocky.cli import main
from rocky.commands.audit import audit_project, is_secret_file
from rocky.commands.status import Status, flags, parse_status


def make_repo(path, files=None, commit=True):
    path.mkdir(parents=True, exist_ok=True)
    git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    for name, text in (files or {}).items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    if commit:
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "init"], check=True)
    return git


# --- todos ---


def test_todo_roundtrip(tmp_path):
    todos.add(tmp_path, "first")
    todos.add(tmp_path, "second")
    assert [(i.number, i.done, i.text) for i in todos.items(tmp_path)] == [
        (1, False, "first"),
        (2, False, "second"),
    ]
    todos.mark_done(tmp_path, 1)
    assert todos.open_count(tmp_path) == 1
    todos.remove(tmp_path, 2)
    assert [i.text for i in todos.items(tmp_path)] == ["first"]
    assert (tmp_path / "TODO.md").read_text().startswith("# TODO")


def test_todo_keeps_other_lines(tmp_path):
    (tmp_path / "TODO.md").write_text("# Notes\n\nsome prose\n- [ ] a\n")
    todos.add(tmp_path, "b")
    todos.mark_done(tmp_path, 2)
    assert (tmp_path / "TODO.md").read_text() == "# Notes\n\nsome prose\n- [ ] a\n- [x] b\n"


def test_todo_errors(tmp_path, capsys):
    with pytest.raises(Exception, match="no todo #3"):
        todos.mark_done(tmp_path, 3)
    with pytest.raises(Exception, match="empty"):
        todos.add(tmp_path, "  ")


def test_todo_command(projects_root, monkeypatch, capsys):
    project = projects_root / "work" / "api"
    project.mkdir(parents=True)
    monkeypatch.chdir(project)
    assert main(["todo", "add", "wire", "auth"]) == 0
    assert main(["todo", "add", "ship"]) == 0
    assert main(["todo", "done", "1"]) == 0
    capsys.readouterr()
    assert main(["todo"]) == 0
    out = capsys.readouterr().out
    assert "ship" in out and "wire auth" not in out
    assert main(["todo", "-a", "-p", "api"]) == 0
    assert "wire auth" in capsys.readouterr().out
    assert main(["todo", "bogus"]) == 1


def test_todo_needs_a_project(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["todo"]) == 1
    assert "not inside a project" in capsys.readouterr().err


# --- status ---


def test_parse_status():
    text = (
        "# branch.oid abc\n# branch.head main\n# branch.upstream origin/main\n"
        "# branch.ab +2 -1\n1 .M N... 100644 100644 100644 a b file.py\n? new.txt\n? other.txt\n"
    )
    st = parse_status(text)
    assert (st.branch, st.upstream, st.ahead, st.behind) == ("main", "origin/main", 2, 1)
    assert (st.changed, st.untracked) == (1, 2)
    assert flags(st, True) == ["~1 changed", "?2 untracked", "↑2 to push", "↓1 to pull"]


def test_flags_upstream():
    assert flags(Status(branch="main"), has_remote=False) == []
    assert flags(Status(branch="main"), has_remote=True) == ["no upstream"]


def test_status_dashboard(projects_root, capsys):
    make_repo(projects_root / "work" / "clean-one", {"a": "1"})
    make_repo(projects_root / "work" / "dirty-one", {"a": "1"})
    (projects_root / "work" / "dirty-one" / "a").write_text("2")
    (projects_root / "personal" / "plain").mkdir(parents=True)
    assert main(["status"]) == 0
    out = capsys.readouterr().out
    assert "clean-one" in out and "~1 changed" in out and "no git" in out

    assert main(["status", "--dirty"]) == 0
    out = capsys.readouterr().out
    assert "clean-one" not in out and "dirty-one" in out

    assert main(["status", "dirty-one"]) == 0
    assert "M a" in capsys.readouterr().out


# --- audit ---


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (".env", True),
        (".env.local", True),
        ("apps/api/.env", True),
        (".env.example", False),
        (".env.sample", False),
        (".env.example.compose", False),
        ("server.pem", True),
        ("id_rsa", True),
        ("README.md", False),
        ("environment.ts", False),
    ],
)
def test_is_secret_file(name, expected):
    assert is_secret_file(name) is expected


def test_audit_clean(tmp_path):
    make_repo(tmp_path / "p", {".gitignore": ".env\n", ".env.example": "X=\n", "a.txt": "hi"})
    assert audit_project(tmp_path / "p") == []


def test_audit_tracked_env_and_history(tmp_path):
    repo = tmp_path / "p"
    git = make_repo(repo, {".env": "KEY=1\n", "a.txt": "x"})
    messages = [f.message for f in audit_project(repo)]
    assert ".env is tracked by git" in messages
    assert "no .gitignore" in messages

    (repo / ".gitignore").write_text(".env\n")
    subprocess.run([*git, "rm", "-q", "--cached", ".env"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "untrack"], check=True)
    messages = [f.message for f in audit_project(repo)]
    assert not any("tracked by git" in m for m in messages)
    assert any("still in history" in m for m in messages)


def test_audit_secret_content_hides_value(tmp_path):
    repo = tmp_path / "p"
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    make_repo(repo, {".gitignore": ".env\n", "cfg.py": f"x = 1\nkey = '{secret}'\n"})
    findings = audit_project(repo)
    assert [f.message for f in findings] == ["secret-looking value at cfg.py:2"]
    assert secret not in findings[0].message


def test_audit_env_not_ignored(tmp_path):
    make_repo(tmp_path / "p", {".gitignore": "dist/\n", ".env.example": ""})
    assert [f.message for f in audit_project(tmp_path / "p")] == [".env is not git-ignored"]


def test_audit_lockfile_and_no_git(tmp_path):
    repo = tmp_path / "p"
    make_repo(repo, {".gitignore": ".env\n", "package.json": "{}"})
    assert [f.message for f in audit_project(repo)] == ["package.json has no lockfile"]
    plain = tmp_path / "q"
    plain.mkdir()
    assert [f.message for f in audit_project(plain)] == ["not a git repository"]


def test_audit_exit_code(projects_root, capsys):
    make_repo(projects_root / "work" / "leaky", {".env": "K=1\n"})
    assert main(["audit", "leaky"]) == 1
    assert "HIGH" in capsys.readouterr().out
    make_repo(projects_root / "work" / "fine", {".gitignore": ".env\n"})
    assert main(["audit", "fine"]) == 0


# --- grouped projects ---


def test_grouped_projects(projects_root, capsys, monkeypatch):
    from rocky import projects

    for name in ("intera-api", "intera-web"):
        (projects_root / "work" / "Intera" / name).mkdir(parents=True)
        (projects_root / "work" / "Intera" / name / "package.json").write_text("{}")
    (projects_root / "work" / "Intera" / "notes.md").write_text("x")
    (projects_root / "work" / "solo").mkdir()  # plain folder, no markers: still a project
    (projects_root / "work" / "app").mkdir()
    (projects_root / "work" / "app" / "package.json").write_text("{}")
    (projects_root / "work" / "app" / "packages" / "ui").mkdir(parents=True)  # not a group

    assert projects.all_projects() == [
        "work/Intera/intera-api",
        "work/Intera/intera-web",
        "work/app",
        "work/solo",
    ]
    names = projects.all_projects()
    assert projects.resolve("intera-api", names) == ["work/Intera/intera-api"]
    assert projects.resolve("Intera/intera-web", names) == ["work/Intera/intera-web"]
    assert projects.resolve("intera", names) == names[:2]
    assert projects.find("intera-web") == projects_root / "work" / "Intera" / "intera-web"

    monkeypatch.chdir(projects_root / "work" / "Intera" / "intera-api")
    assert projects.current() == projects_root / "work" / "Intera" / "intera-api"
    monkeypatch.chdir(projects_root / "work" / "app" / "packages" / "ui")
    assert projects.current() == projects_root / "work" / "app"
    monkeypatch.chdir(projects_root / "work" / "Intera")
    assert projects.current() is None

    assert main(["list", "work"]) == 0
    out = capsys.readouterr().out
    assert "  Intera/\n    intera-api" in out and "\n  solo" in out


def test_new_in_group(projects_root, capsys):
    from rocky.spec import Spec

    (projects_root / "work" / "Intera" / "intera-api").mkdir(parents=True)
    (projects_root / "work" / "Intera" / "intera-api" / "package.json").write_text("{}")
    spec = Spec(name="intera-crm", category="work", group="Intera", stack="go")
    assert spec.dir == projects_root / "work" / "Intera" / "intera-crm"
    spec.validate()
    assert main(["new", "intera-crm", "-c", "work", "-g", "Intera", "-t", "go", "--no-code"]) == 0
    assert (projects_root / "work" / "Intera" / "intera-crm" / "main.go").exists()
    from rocky import projects

    assert "work/Intera/intera-crm" in projects.all_projects()

    assert projects.groups("work") == ["Intera"]
    # a project can't act as a group; bad names are rejected
    assert main(["new", "x", "-c", "work", "-g", "Intera/intera-api", "--no-code"]) == 1
    (projects_root / "work" / "app").mkdir()
    (projects_root / "work" / "app" / "package.json").write_text("{}")
    assert main(["new", "y", "-c", "work", "-g", "app", "-t", "go", "--no-code"]) == 1
    assert "is a project" in capsys.readouterr().err


def test_extra_roots(projects_root, tmp_path, capsys, monkeypatch):
    from rocky import projects

    other = tmp_path / "winprojects"
    (other / "clients" / "spectra").mkdir(parents=True)
    (other / "clients" / "spectra" / "package.json").write_text("{}")
    (projects_root / "work" / "api").mkdir(parents=True)

    assert main(["root"]) == 0
    assert projects.all_projects() == ["work/api"]

    assert main(["root", "add", str(other)]) == 0
    assert "1 project(s)" in capsys.readouterr().out
    assert projects.all_projects() == ["clients/spectra", "work/api"]
    assert projects.find("spectra") == other / "clients" / "spectra"
    assert projects.label(other / "clients" / "spectra") == "clients/spectra"

    monkeypatch.chdir(other / "clients" / "spectra")
    assert projects.current() == other / "clients" / "spectra"
    assert main(["todo", "add", "ship it"]) == 0
    assert (other / "clients" / "spectra" / "TODO.md").exists()
    assert main(["list", "clients"]) == 0
    assert "spectra" in capsys.readouterr().out

    assert main(["root", "add", str(other)]) == 1  # already added
    assert main(["root", "rm", str(other)]) == 0
    assert projects.all_projects() == ["work/api"]
    assert main(["root", "rm", str(other)]) == 1


def test_extra_root_label_clash(projects_root, tmp_path):
    from rocky import projects
    from rocky.util import save_extra_roots

    other = tmp_path / "win"
    for base in (projects_root, other):
        (base / "work" / "app").mkdir(parents=True)
    save_extra_roots([other])
    assert projects.all_projects() == ["win/work/app", "work/app"]


def test_ignore_list(projects_root, capsys):
    from rocky import projects

    for name in ("keep", "skip"):
        (projects_root / "work" / name).mkdir(parents=True)
        (projects_root / "work" / name / "package.json").write_text("{}")
    assert main(["ignore"]) == 0
    assert "nothing ignored" in capsys.readouterr().out
    assert main(["ignore", "add", "work/skip"]) == 0
    assert projects.all_projects() == ["work/keep"]
    assert main(["ignore", "add", "work/skip"]) == 1
    assert main(["ignore", "rm", "nope"]) == 1
    # roots survive an ignore edit, and a bare folder name also matches
    other = projects_root.parent / "elsewhere"
    (other / "work" / "keep2").mkdir(parents=True)
    assert main(["root", "add", str(other)]) == 0
    assert main(["ignore", "add", "keep2"]) == 0
    assert projects.all_projects() == ["work/keep"]
    assert main(["root"]) == 0 and str(other) in capsys.readouterr().out
    assert main(["ignore", "rm", "work/skip"]) == 0
    assert projects.all_projects() == ["work/keep", "work/skip"]


def test_git_timeout(tmp_path, monkeypatch):
    import subprocess

    from rocky.commands import status
    from rocky.util import GitTimeout, git

    make_repo(tmp_path / "repo", {"a": "1"})

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 1)

    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(GitTimeout):
        git(tmp_path / "repo", "status", timeout=1)
    st, _ = status.inspect(tmp_path / "repo", timeout=1)
    assert st is not None and st.timed_out
    assert "timed out" in status.flags(st, True)[0]


def test_status_runs_in_parallel_and_keeps_order(projects_root, capsys):
    for name in ("b-proj", "a-proj", "c-proj"):
        make_repo(projects_root / "work" / name, {"f": "1"})
    assert main(["status"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert [line.split()[0] for line in lines] == ["work/a-proj", "work/b-proj", "work/c-proj"]


def test_windows_path():
    from pathlib import Path

    from rocky.util import windows_path

    assert windows_path(Path("/mnt/c/Users/HP/Projects/x")) == "C:\\Users\\HP\\Projects\\x"
    assert windows_path(Path("/mnt/d/a")) == "D:\\a"
    assert windows_path(Path("/home/hp/projects")) is None
    assert windows_path(Path("/mnt/wsl/x")) is None
