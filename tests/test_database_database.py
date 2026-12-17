import sqlite3
from types import SimpleNamespace
import uuid
import pytest

from yardstiq.database import data_base as db


@pytest.fixture(autouse=True)
def in_memory_db(monkeypatch):
    """Remplace la connexion fichier par une base SQLite en mémoire propre à chaque test."""
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()

    cur.execute(
        """
    CREATE TABLE algorithms (
        uuid TEXT PRIMARY KEY,
        problem TEXT NOT NULL,
        version TEXT NOT NULL,
        hash TEXT NOT NULL,
        constraints TEXT NOT NULL,
        storage TEXT NOT NULL
    )
    """
    )
    cur.execute(
        """
    CREATE TABLE modules (
        uuid TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        version TEXT NOT NULL,
        hash TEXT NOT NULL,
        tags TEXT NOT NULL,
        constraints TEXT NOT NULL,
        storage TEXT NOT NULL
    )
    """
    )
    conn.commit()

    monkeypatch.setattr(db, "inst", conn)
    monkeypatch.setattr(db, "cursor", cur)

    yield conn
    conn.close()


def make_module_def(name="mod_test", version="1.0", tags=None):
    return SimpleNamespace(name=name, version=version, tags=tags or ["cpu", "v1"])


def make_algo_def(name="tsp", problem="tsp", version="1.0"):
    return SimpleNamespace(name=name, problem=problem, version=version)

DEFAULT_CONSTRAINTS = {"min_qubits": 4}
DEFAULT_STORAGE = "qall"


def test_add_and_get_module():
    mod_def = make_module_def(name="encoder", version="1.2", tags=["nlp"])
    mod_uuid = db.add_module(
        mod_def, "hash_mod_1", DEFAULT_CONSTRAINTS, DEFAULT_STORAGE
    )
    assert mod_uuid is not None

    fetched = db.get_module(mod_uuid)
    assert fetched is not None
    assert fetched.id == mod_uuid
    assert fetched.name == "encoder"
    assert fetched.version == "1.2.0"
    assert fetched.hash == "hash_mod_1"
    assert fetched.tags == ["nlp"]
    assert fetched.constraints == DEFAULT_CONSTRAINTS
    assert fetched.storage == DEFAULT_STORAGE


def test_add_module_duplicate_hash_returns_none():
    mod_def = make_module_def()
    first_uuid = db.add_module(mod_def, "same_hash", {}, DEFAULT_STORAGE)
    assert first_uuid is not None
    assert db.add_module(mod_def, "same_hash", {}, DEFAULT_STORAGE) is None


def test_add_module_auto_increments_version():
    mod_def = make_module_def(name="encoder", version="1.0")
    u1 = db.add_module(mod_def, "h1", {}, DEFAULT_STORAGE)
    u2 = db.add_module(mod_def, "h2", {}, DEFAULT_STORAGE)

    assert db.get_module(u1).version == "1.0.0"
    assert db.get_module(u2).version == "1.0.1"


def test_list_and_clear_modules():
    db.add_module(make_module_def(name="m1"), "h1", {}, DEFAULT_STORAGE)
    db.add_module(make_module_def(name="m2"), "h2", {}, DEFAULT_STORAGE)

    listed = db.list_modules()
    assert set(listed.keys()) == {"m1", "m2"}

    db.clear_module()
    assert db.list_modules() == {}


def test_delete_module_exact_and_prefix():
    mod_uuid = db.add_module(make_module_def(), "h1", {}, DEFAULT_STORAGE)
    assert db.delete_module(mod_uuid[:8]) is True
    assert db.get_module(mod_uuid) is None

    mod_uuid_2 = db.add_module(make_module_def(), "h2", {}, DEFAULT_STORAGE)
    assert db.delete_module(mod_uuid_2) is True
    assert db.get_module(mod_uuid_2) is None


def test_delete_module_not_found_raises_lookup_error():
    with pytest.raises(LookupError, match="No module found"):
        db.delete_module("deadbeef")


def test_delete_module_ambiguous_prefix_raises_value_error(monkeypatch):
    uuids = iter(
        [
            "aaaa1111-0000-0000-0000-000000000001",
            "aaaa1111-0000-0000-0000-000000000002",
        ]
    )
    monkeypatch.setattr(uuid, "uuid4", lambda: next(uuids))

    db.add_module(make_module_def(name="m1"), "h1", {}, DEFAULT_STORAGE)
    db.add_module(make_module_def(name="m2"), "h2", {}, DEFAULT_STORAGE)

    with pytest.raises(ValueError):
        db.delete_module("aaaa1111")


def test_add_and_get_algorithm():
    algo_def = make_algo_def(
        name="graph_color", problem="graph_color", version="2.0"
    )
    algo_uuid = db.add_algorithm(
        algo_def, "hash_algo_1", DEFAULT_CONSTRAINTS, DEFAULT_STORAGE
    )
    assert algo_uuid is not None

    fetched = db.get_algorithm(algo_uuid)
    assert fetched is not None
    assert fetched.id == algo_uuid
    assert fetched.problem == "graph_color"
    assert fetched.version == "2.0.0"
    assert fetched.hash == "hash_algo_1"
    assert fetched.constraints == DEFAULT_CONSTRAINTS
    assert fetched.storage == DEFAULT_STORAGE


def test_add_algorithm_duplicate_hash_returns_none():
    algo_def = make_algo_def()
    first = db.add_algorithm(algo_def, "dup_hash", {}, DEFAULT_STORAGE)
    assert first is not None
    assert db.add_algorithm(algo_def, "dup_hash", {}, DEFAULT_STORAGE) is None


def test_add_algorithm_auto_increments_version():
    algo_def = make_algo_def(name="tsp", problem="tsp", version="0.1")
    u1 = db.add_algorithm(algo_def, "h1", {}, DEFAULT_STORAGE)
    u2 = db.add_algorithm(algo_def, "h2", {}, DEFAULT_STORAGE)

    assert db.get_algorithm(u1).version == "0.1.0"
    assert db.get_algorithm(u2).version == "0.1.1"


def test_list_and_clear_algorithms():
    db.add_algorithm(
        make_algo_def(name="p1", problem="p1"), "h1", {}, DEFAULT_STORAGE
    )
    db.add_algorithm(
        make_algo_def(name="p2", problem="p2"), "h2", {}, DEFAULT_STORAGE
    )

    listed = db.list_algorithms()
    assert set(listed.keys()) == {"p1", "p2"}

    db.clear_algorithm()
    assert db.list_algorithms() == {}


def test_delete_algorithm_success_and_errors(monkeypatch):
    uuids = iter(["bbbb2222-1111", "bbbb2222-2222"])
    monkeypatch.setattr(uuid, "uuid4", lambda: next(uuids))

    db.add_algorithm(
        make_algo_def(name="p1", problem="p1"), "h1", {}, DEFAULT_STORAGE
    )
    db.add_algorithm(
        make_algo_def(name="p2", problem="p2"), "h2", {}, DEFAULT_STORAGE
    )

    with pytest.raises(ValueError):
        db.delete_algorithm("bbbb2222")

    assert db.delete_algorithm("bbbb2222-1111") is True
    assert db.get_algorithm("bbbb2222-1111") is None

    with pytest.raises(LookupError):
        db.delete_algorithm("nonexistent")


def test_get_nonexistent_returns_none():
    assert db.get_module("non-existent") is None
    assert db.get_algorithm("non-existent") is None