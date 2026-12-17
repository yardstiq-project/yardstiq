import pytest
from types import SimpleNamespace
from yardstiq.database import utils


def test_module_conversion():
    row = (
        "uuid-123",
        "mon_module",
        "1.0.0",
        "hash_abc",
        '["tag1", "tag2"]',
        '{"min_qubits": 4}',
        "qall",
    )
    mod = utils._module(row)
    assert mod.id == "uuid-123"
    assert mod.name == "mon_module"
    assert mod.version == "1.0.0"
    assert mod.hash == "hash_abc"
    assert mod.tags == ["tag1", "tag2"]
    assert mod.constraints == {"min_qubits": 4}
    assert mod.storage == "qall"


def test_module_conversion_empty_tags():
    row = ("uuid-123", "mon_module", "1.0.0", "hash_abc", "", "", "qall")
    mod = utils._module(row)
    assert mod.tags == []
    assert mod.constraints == {}
    assert mod.storage == "qall"


def test_algorithm_conversion():
    row = ("uuid-456", "sorting", "2.1.0", "hash_xyz", '{"min_shots": 100}', "qall")
    algo = utils._algorithm(row)
    assert algo.id == "uuid-456"
    assert algo.name == "sorting:2.1.0"
    assert algo.problem == "sorting"
    assert algo.version == "2.1.0"
    assert algo.hash == "hash_xyz"
    assert algo.constraints == {"min_shots": 100}
    assert algo.storage == "qall"


def test_create_module_dict():
    rows = [
        ("id-1", "mod_a", "1.0.0", "h1", '["fast"]', "{}", "qall"),
        ("id-2", "mod_a", "1.0.1", "h2", "[]", "{}", "qall"),
        ("id-3", "mod_b", "2.0.0", "h3", '["gpu"]', "{}", "qall"),
    ]
    grouped = utils.create_module_dict(rows)
    assert set(grouped.keys()) == {"mod_a", "mod_b"}
    assert len(grouped["mod_a"]) == 2
    assert len(grouped["mod_b"]) == 1


def test_create_algorithm_dict():
    rows = [
        ("id-1", "tsp", "1.0.0", "h1", "{}", "qall"),
        ("id-2", "tsp", "1.0.1", "h2", "{}", "qall"),
        ("id-3", "knapsack", "1.0.0", "h3", "{}", "qall"),
    ]
    grouped = utils.create_algorithm_dict(rows)
    assert set(grouped.keys()) == {"tsp", "knapsack"}
    assert len(grouped["tsp"]) == 2
    assert len(grouped["knapsack"]) == 1

class TestDetermineVersion:
    def test_first_version_starts_at_zero(self):
        version = utils.determine_version("mod_a", "1.0", getter=lambda _: [])
        assert version == "1.0.0"

    def test_increments_highest_numeric_patch(self):
        existing = [
            SimpleNamespace(version="1.0.0"),
            SimpleNamespace(version="1.0.3"),
            SimpleNamespace(version="1.0.1"),
            SimpleNamespace(version="2.0.9"),
            SimpleNamespace(version="1.0.beta"),
        ]
        version = utils.determine_version("mod_a", " 1.0 ", getter=lambda _: existing)
        assert version == "1.0.4"

    def test_empty_base_version_raises_value_error(self):
        with pytest.raises(ValueError, match="Base version cannot be empty"):
            utils.determine_version("mod_a", "   ", getter=lambda _: [])
