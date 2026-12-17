from enum import Enum
from types import SimpleNamespace
import pytest

import yardstiq.core.check_compatibility as cc
from yardstiq.object.engine_type import EngineType


class DummyEnum(Enum):
    ONLINE = "online"
    GATE = "gate_based"


def make_algorithm(
    name="tsp:1.0.0",
    algo_hash="hash_123",
    storage=None,
    constraints=None,
):
    return SimpleNamespace(
        name=name,
        hash=algo_hash,
        storage=storage if storage is not None else EngineType.QALL_HASH.value,
        constraints=constraints if constraints is not None else {},
    )


class TestHelpers:
    def test_normalize_val(self):
        assert cc._normalize_val(DummyEnum.ONLINE) == "online"
        assert cc._normalize_val([DummyEnum.ONLINE, "raw"]) == ["online", "raw"]
        assert cc._normalize_val((DummyEnum.GATE,)) == ["gate_based"]
        assert cc._normalize_val(42) == 42

    def test_meets_constraint_min_and_max(self):
        assert cc._meets_constraint("min_qubits", required=10, available=20) is True
        assert cc._meets_constraint("min_qubits", required=25, available=20) is False
        assert cc._meets_constraint("max_noise", required=0.05, available=0.01) is True
        assert cc._meets_constraint("max_noise", required=0.01, available=0.05) is False

    def test_meets_constraint_collections_and_strings(self):
        assert (
            cc._meets_constraint("qpu_gateset", ["cx", "rz"], ["cx", "rz", "sx"])
            is True
        )
        assert (
            cc._meets_constraint("qpu_gateset", ["cx", "toffoli"], ["cx", "rz"])
            is False
        )
        assert cc._meets_constraint("qpu_gateset", ["cx"], "cx") is False
        assert cc._meets_constraint("qpu_topology", "grid", "grid") is True
        assert cc._meets_constraint("qpu_topology", "grid", "grid_extended") is False


class TestCompatibilityChecker:
    def test_algorithm_compatibility_outcomes(self):
        algo = make_algorithm(
            algo_hash="h1",
            constraints={
                "min_qubits": 10,
                "min_shots": 50_000,
                "qpu_technology": "trapped_ion",
                "unknown_key": 123,
            },
        )
        qpu_constraints = {
            "min_qubits": 20,
            "min_shots": 10_000,
            "qpu_technology": None,
        }

        comp = cc._algorithm_compatibility(
            algo, qpu_constraints, EngineType.QALL_HASH.value
        )

        assert comp.status is False
        assert comp.constraints["Storage type"][2] == "[bold green]OK[/bold green]"
        assert comp.constraints["min_qubits"][2] == "[bold green]OK[/bold green]"
        assert comp.constraints["min_shots"][2] == "[bold red]FAIL[/bold red]"
        assert comp.constraints["qpu_technology"][2] == "[yellow]SKIP[/yellow]"
        assert comp.constraints["unknown_key"][2] == "[yellow]SKIP[/yellow]"

    def test_compatibility_checker_filters_storage_and_evaluates(self, monkeypatch):
        a_ok = make_algorithm(
            name="tsp:ok",
            algo_hash="h1",
            storage=EngineType.QALL_HASH.value,
            constraints={"min_qubits": 4},
        )
        a_wrong_storage = make_algorithm(
            name="tsp:other_store",
            algo_hash="h2",
            storage="incompatible_storage",
            constraints={"min_qubits": 4},
        )

        monkeypatch.setattr(
            cc, "list_algorithms", lambda: {"tsp": [a_ok, a_wrong_storage]}
        )

        results = cc.compatibility_checker(
            "tsp", {"min_qubits": 8}, EngineType.QALL_HASH
        )

        assert len(results) == 2
        assert results[0].status is True
        assert results[0].algorithm is a_ok
        assert results[1].status is False
        assert (
            results[1].constraints["Storage type"][2] == "[bold red]FAIL[/bold red]"
        )

    def test_compatibility_checker_unknown_problem_raises(self, monkeypatch):
        monkeypatch.setattr(cc, "list_algorithms", lambda: {})
        with pytest.raises(LookupError, match="No registered algorithms found"):
            cc.compatibility_checker("maxcut", {}, EngineType.QALL_HASH)