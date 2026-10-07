import pytest

from rocky.cli import build_parser, main


def test_help_lists_commands(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    for command in ("new", "list", "open", "doctor"):
        assert command in out


@pytest.mark.parametrize("alias", ["np", "newproject", "newproj"])
def test_new_aliases(alias):
    args = build_parser().parse_args([alias, "x"])
    assert args.name == "x"


def test_list_aliases():
    for alias in ("ls", "projects"):
        assert build_parser().parse_args([alias]).command in ("list", alias)


def test_new_rejects_bad_input(capsys):
    assert main(["new", "Bad_Name", "--no-code"]) == 1
    assert "kebab-case" in capsys.readouterr().err


def test_new_needs_terminal_for_menus(capsys):
    assert main(["new"]) == 1
    assert "terminal" in capsys.readouterr().err


def test_list_and_open(projects_root, capsys):
    (projects_root / "work" / "bliz-api").mkdir(parents=True)
    (projects_root / "personal" / "bliz-web").mkdir(parents=True)
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "bliz-api" in out and "bliz-web" in out

    from rocky.commands.open_project import all_projects, resolve

    projects = all_projects()
    assert resolve("bliz-api", projects) == ["work/bliz-api"]
    assert resolve("work/bliz-api", projects) == ["work/bliz-api"]
    assert resolve("BLIZ-A", projects) == ["work/bliz-api"]
    assert sorted(resolve("bliz", projects)) == ["personal/bliz-web", "work/bliz-api"]
    assert resolve("zzz", projects) == []


def test_help_command(capsys):
    for argv, expected in ((["help"], "new"), (["help", "new"], "architectures")):
        with pytest.raises(SystemExit) as exc:
            main(argv)
        assert exc.value.code == 0
        assert expected in capsys.readouterr().out
