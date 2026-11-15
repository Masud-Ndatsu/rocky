import pytest

from rocky.scaffold import compose, env_example, workspace_yaml
from rocky.spec import Spec, split_csv
from rocky.util import RockyError


def test_valid_defaults():
    Spec(name="my-app").validate()


@pytest.mark.parametrize("name", ["Bad_Name", "-x", "has space", "UPPER", ""])
def test_bad_names(name):
    with pytest.raises(RockyError, match="kebab-case"):
        Spec(name=name).validate()


def test_bad_category_and_arch():
    with pytest.raises(RockyError, match="category"):
        Spec(name="x", category="nope").validate()
    with pytest.raises(RockyError, match="arch"):
        Spec(name="x", arch="nope").validate()


def test_existing_dir_rejected(projects_root):
    (projects_root / "personal" / "taken").mkdir(parents=True)
    with pytest.raises(RockyError, match="already exists"):
        Spec(name="taken").validate()


def test_monorepo_is_pnpm_only():
    with pytest.raises(RockyError, match="pnpm only"):
        Spec(name="x", arch="monorepo", pm="npm").validate()


def test_monorepo_apps_validated():
    with pytest.raises(RockyError, match="unknown app"):
        Spec(name="x", arch="monorepo", apps=["web", "nope"]).validate()
    with pytest.raises(RockyError, match="at least one"):
        Spec(name="x", arch="monorepo", apps=[]).validate()


def test_microservices_rules():
    with pytest.raises(RockyError, match="--services"):
        Spec(name="x", arch="microservices", stack="api").validate()
    with pytest.raises(RockyError, match="duplicate"):
        Spec(name="x", arch="microservices", stack="go", services=["a", "a"]).validate()
    with pytest.raises(RockyError, match="stack"):
        Spec(name="x", arch="microservices", stack="next", services=["a"]).validate()
    Spec(name="x", arch="microservices", stack="go", services=["auth", "orders"]).validate()


def test_gh_needs_git():
    with pytest.raises(RockyError, match="--gh needs git"):
        Spec(name="x", gh=True, git=False).validate()


def test_split_csv():
    assert split_csv("a, b,,c ") == ["a", "b", "c"]


# --- generated config ---


def test_compose_none_when_no_infra():
    assert compose(Spec(name="x")) is None


def test_compose_pg_only_has_only_postgres_volume():
    # regression: the bash version aborted when only --pg was given
    text = compose(Spec(name="x", pg=True))
    assert "postgres_data:" in text
    assert "redis" not in text


def test_compose_microservices_ports_and_deps():
    spec = Spec(name="x", arch="microservices", stack="go", services=["auth", "orders"], pg=True)
    text = compose(spec)
    assert '"3001:3000"' in text and '"3002:3000"' in text
    assert "build: ./services/orders" in text
    assert "postgres: { condition: service_healthy }" in text


def test_env_example_has_placeholders_only():
    text = env_example(Spec(name="my-db", pg=True, redis=True))
    assert "POSTGRES_DB=my_db" in text
    assert "REDIS_URL=" in text
    assert "change-me" in text


def test_workspace_yaml_allows_web_builds_only_with_web():
    assert "sharp: true" in workspace_yaml(Spec(name="x", arch="monorepo", apps=["web", "api"]))
    assert "sharp" not in workspace_yaml(Spec(name="x", arch="monorepo", apps=["api"]))
    assert "esbuild: true" in workspace_yaml(Spec(name="x", arch="monorepo", apps=["api"]))


def test_nest_and_expo_stacks():
    from rocky import scaffold
    from rocky.spec import Spec

    nest = Spec(name="chenji-api", category="work", stack="nest", pg=True)
    nest.validate()
    assert nest.required_tools() == ["git", "pnpm", "node"]
    assert "PORT=3000" in scaffold.env_example(nest)
    info = scaffold.doc_info(nest)
    assert info["dev"] == "pnpm start:dev" and "pnpm test" in info["checks"]

    expo = Spec(name="chenji-app", category="work", stack="expo")
    expo.validate()
    assert expo.required_tools() == ["git", "npx", "node"]
    assert "EXPO_PUBLIC_API_URL" in scaffold.env_example(expo)
    assert scaffold.doc_info(expo)["label"] == "npm"
