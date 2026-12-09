from enum import Enum
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from qall.core.workflow_run import WorkflowRunStatus
from qall.object.resource import ExecutionMode

import yardstiq.engine.qall_engine as qe
from yardstiq.engine.qall_engine import Qall, collect_constraints


class DummyEnum(Enum):
    SUPERCONDUCTING = "superconducting"
    ONLINE = "online"
    GATE = "gate_based"


# --- Fixtures & Helpers ---


@pytest.fixture(autouse=True)
def clear_lru_caches():
    """Vide les caches LRU avant et après chaque test pour éviter les fuites d'état."""
    qe._get_block_registry.cache_clear()
    qe._get_local_provider.cache_clear()
    yield
    qe._get_block_registry.cache_clear()
    qe._get_local_provider.cache_clear()


def make_resource(
    name="qpu_alpha",
    res_id="res-001",
    available_qubits=20,
    max_shots=10_000,
    max_ops=5_000,
    modality=DummyEnum.SUPERCONDUCTING,
    gateset=None,
    mcm_support=True,
    topology="heavy-hex",
):
    qpu = SimpleNamespace(
        provider="ibm",
        type=DummyEnum.GATE,
        modality=modality,
        available_qubits=available_qubits,
        max_shots=max_shots,
        max_ops=max_ops,
        gateset=gateset if gateset is not None else ["cx", "rz", "sx"],
        mcm_support=mcm_support,
        topology=topology,
        technology=None,
    )
    price = SimpleNamespace(price_per_hour=12.5, currency="EUR")
    return SimpleNamespace(
        id=res_id,
        name=name,
        provider="scaleway",
        region="par-1",
        availability=DummyEnum.ONLINE,
        price=price,
        qpu=qpu,
    )


def make_workflow_info(
    local=True, classic_local=False, qpu="qpu_alpha", dataset="data_01"
):
    return SimpleNamespace(
        local=local,
        classic_local=classic_local,
        config=SimpleNamespace(qpu=qpu),
        instance=SimpleNamespace(dataset=dataset),
    )


def make_algorithm(name="tsp:1.0.0", version="1.0.0", algo_hash="hash_123"):
    return SimpleNamespace(name=name, version=version, hash=algo_hash, problem="tsp")


class TestHelpersAndConstraints:
    def test_normalize_val(self):
        assert Qall._normalize_val(DummyEnum.ONLINE) == "online"
        assert Qall._normalize_val([DummyEnum.ONLINE, "raw"]) == ["online", "raw"]
        assert Qall._normalize_val((DummyEnum.GATE,)) == ["gate_based"]
        assert Qall._normalize_val(42) == 42

    def test_meets_constraint_min_and_max(self):
        assert Qall._meets_constraint("min_qubits", required=10, available=20) is True
        assert Qall._meets_constraint("min_qubits", required=25, available=20) is False
        assert (
            Qall._meets_constraint("max_noise", required=0.05, available=0.01) is True
        )
        assert (
            Qall._meets_constraint("max_noise", required=0.01, available=0.05) is False
        )

    def test_meets_constraint_collections_and_strings(self):
        assert (
            Qall._meets_constraint("qpu_gateset", ["cx", "rz"], ["cx", "rz", "sx"])
            is True
        )
        assert (
            Qall._meets_constraint("qpu_gateset", ["cx", "toffoli"], ["cx", "rz"])
            is False
        )
        assert Qall._meets_constraint("qpu_gateset", ["cx"], "cx") is False
        assert Qall._meets_constraint("qpu_topology", "grid", "grid") is True
        assert Qall._meets_constraint("qpu_topology", "grid", "grid_extended") is False


class TestResources:
    def test_check_availability_success_and_errors(self):
        r1 = make_resource(name="qpu_1")
        r2 = make_resource(name="qpu_2")
        r1_dup = make_resource(name="qpu_1")

        assert Qall._check_availability("qpu_1", [r1, r2]) is r1

        with pytest.raises(LookupError, match="Hardware 'unknown' not found"):
            Qall._check_availability("unknown", [r1, r2])

        with pytest.raises(ValueError, match="Multiple resources"):
            Qall._check_availability("qpu_1", [r1, r1_dup])

    def test_get_resources_local(self, monkeypatch):
        expected = [make_resource()]
        mock_client = MagicMock()
        mock_client.list_quantum_resources.return_value = expected
        monkeypatch.setattr(qe, "LocalWorkflowProviderClient", lambda: mock_client)

        res = Qall._get_resources(local=True)
        assert res == expected
        mock_client.list_quantum_resources.assert_called_once()

    def test_get_resources_remote_success_and_failure(self, monkeypatch):
        expected = [make_resource()]
        mock_provider = MagicMock()
        mock_provider.list_quantum_resources.return_value = expected

        monkeypatch.setattr(qe, "log_to_provider", lambda: mock_provider)
        assert Qall._get_resources(local=False) == expected

        monkeypatch.setattr(qe, "log_to_provider", lambda: None)
        with pytest.raises(ConnectionError, match="Provider client is required"):
            Qall._get_resources(local=False)

    def test_find_resource(self, monkeypatch):
        r1 = make_resource(name="target_qpu")
        monkeypatch.setattr(Qall, "_get_resources", lambda local: [r1])

        wf = make_workflow_info(local=True, qpu="target_qpu")
        assert Qall.find_resource(wf) is r1

    def test_resource_summary_formatting(self):
        res = make_resource(
            name="qpu_alpha",
            res_id="id-99",
            available_qubits=32,
            max_shots=2000,
            max_ops=500,
        )
        summary = dict(Qall.resource_summary(res))

        assert "[bold]qpu_alpha[/bold]" in summary["Name:"]
        assert "scaleway (par-1) — QPU backend: ibm" == summary["Provider / Region:"]
        assert "gate_based / superconducting" == summary["Type / Modality:"]
        assert "32 qubits | 2,000 max shots | 500 max ops" == summary["Capacity:"]
        assert "online" in summary["Availability:"]
        assert "12.50 EUR/h" in summary["Availability:"]


class TestExecution:
    @pytest.mark.parametrize(
        "local, classic_local, expected_mode",
        [
            (True, False, ExecutionMode.local),
            (False, True, ExecutionMode.classical_local_quantum_remote),
            (False, False, ExecutionMode.remote),
        ],
    )
    def test_run_selects_right_execution_mode(
        self, monkeypatch, local, classic_local, expected_mode
    ):
        wf = make_workflow_info(local=local, classic_local=classic_local)
        algo = make_algorithm()
        res = make_resource()

        captured = {}

        def fake_run_hash(a, r, w, mode):
            captured["mode"] = mode
            wf_status = SimpleNamespace(status=WorkflowRunStatus.DONE)
            return SimpleNamespace(result=(wf_status, {"output": 42}))

        monkeypatch.setattr(Qall, "_run_algorithm_hash", fake_run_hash)

        out = Qall.run(wf, algo, res)
        assert captured["mode"] == expected_mode
        assert out.result[1] == {"output": 42}

    def test_run_raises_on_empty_or_malformed_result(self, monkeypatch):
        monkeypatch.setattr(
            Qall,
            "_run_algorithm_hash",
            lambda *_: SimpleNamespace(result=("only_one_item",)),
        )
        with pytest.raises(RuntimeError, match="empty or malformed result"):
            Qall.run(make_workflow_info(), make_algorithm(), make_resource())

    def test_run_raises_when_status_not_done(self, monkeypatch):
        failed_wf = SimpleNamespace(status="FAILED")
        monkeypatch.setattr(
            Qall,
            "_run_algorithm_hash",
            lambda *_: SimpleNamespace(result=(failed_wf, None)),
        )
        with pytest.raises(RuntimeError, match="finished with status 'FAILED'"):
            Qall.run(make_workflow_info(), make_algorithm(), make_resource())

    def test_run_algorithm_hash_with_artifact_success(self, monkeypatch):
        monkeypatch.setattr(qe, "push_artifact", lambda payload: "art_hash_999")
        mock_qall_run = MagicMock(return_value=("wf_obj", "data"))
        monkeypatch.setattr(qe, "qall_run", mock_qall_run)
        monkeypatch.setattr(
            qe,
            "WorkflowRun",
            lambda wf, version, result: SimpleNamespace(
                wf=wf, version=version, result=result
            ),
        )

        wf = make_workflow_info(dataset="my_dataset")
        algo = make_algorithm(version="2.1.0", algo_hash="entry_hash")
        res = make_resource(name="qpu_x")

        wf_run = Qall._run_algorithm_hash(algo, res, wf, ExecutionMode.local)

        mock_qall_run.assert_called_once_with(
            entrypoint_hash="entry_hash",
            allowed_qpus=["qpu_x"],
            execution_mode=ExecutionMode.local,
            run_input_artifact_hash="art_hash_999",
        )
        assert wf_run.version == "2.1.0"

    def test_run_algorithm_hash_continues_if_push_artifact_fails(
        self, monkeypatch, caplog
    ):
        def failing_push(_):
            raise ConnectionError("Daemon unreachable")

        monkeypatch.setattr(qe, "push_artifact", failing_push)
        mock_qall_run = MagicMock(return_value=("wf_obj", "data"))
        monkeypatch.setattr(qe, "qall_run", mock_qall_run)
        monkeypatch.setattr(
            qe,
            "WorkflowRun",
            lambda wf, version, result: SimpleNamespace(result=result),
        )

        Qall._run_algorithm_hash(
            make_algorithm(),
            make_resource(),
            make_workflow_info(),
            ExecutionMode.remote,
        )

        assert "Failed to push dataset" in caplog.text
        assert mock_qall_run.call_args.kwargs["run_input_artifact_hash"] is None

    def test_run_algorithm_hash_missing_hash_raises(self):
        algo = make_algorithm(algo_hash="")
        with pytest.raises(ValueError, match="has no registered hash"):
            Qall._run_algorithm_hash(
                algo, make_resource(), make_workflow_info(), ExecutionMode.local
            )


class TestCompatibilityAndDAG:
    def test_collect_constraints_merges_dag_and_handles_cycles(self, monkeypatch):
        nodes = {
            "root": SimpleNamespace(
                resources=SimpleNamespace(
                    quantum=SimpleNamespace(
                        to_dict=lambda: {
                            "min_qubits": 8,
                            "max_depth": 100,
                            "qpu_gateset": ["cx", "h"],
                            "qpu_mcm_support": False,
                            "qpu_technology": None,
                        }
                    )
                ),
                children={"c1": "child_1", "c2": "child_2"},
            ),
            "child_1": SimpleNamespace(
                resources=SimpleNamespace(
                    quantum=SimpleNamespace(
                        to_dict=lambda: {
                            "min_qubits": 16,
                            "max_depth": 50,
                            "qpu_gateset": ["h", "rz"],
                        }
                    )
                ),
                children={"loop": "root"},
            ),
            "child_2": SimpleNamespace(
                resources=SimpleNamespace(
                    quantum=SimpleNamespace(to_dict=lambda: {"min_qubits": 12})
                ),
                children={},
            ),
        }

        mock_registry = MagicMock()
        mock_registry.get_node_from_local.side_effect = lambda h: nodes[h]
        monkeypatch.setattr(qe, "BlockRegistry", lambda: mock_registry)

        constraints = {}
        collect_constraints("root", constraints)

        assert constraints == {
            "min_qubits": 16,
            "max_depth": 50,
            "qpu_gateset": ["cx", "h", "rz"],
        }
        assert mock_registry.get_node_from_local.call_count == 3

    def test_check_algorithm_compatibility_outcomes(self, monkeypatch):
        def fake_collect(node_hash, constraints):
            constraints.update(
                {
                    "min_qubits": 10,
                    "min_shots": 50_000,
                    "qpu_technology": "trapped",
                    "unknown_key": 123,
                }
            )

        monkeypatch.setattr(qe, "collect_constraints", fake_collect)
        monkeypatch.setattr(
            qe,
            "Compatibility",
            lambda **kwargs: SimpleNamespace(**kwargs),
        )

        res = make_resource(available_qubits=20, max_shots=10_000)
        algo = make_algorithm(algo_hash="h1")

        comp = Qall._check_algorithm_compatibility(algo, res)

        assert comp.status is False
        assert comp.constraints["min_qubits"][2] == "[bold green]OK[/bold green]"
        assert comp.constraints["min_shots"][2] == "[bold red]FAIL[/bold red]"
        assert comp.constraints["qpu_technology"][2] == "[yellow]SKIP[/yellow]"
        assert comp.constraints["unknown_key"][2] == "[yellow]SKIP[/yellow]"

    def test_check_algorithm_compatibility_missing_hash(self):
        algo = make_algorithm(algo_hash=None)
        with pytest.raises(ValueError, match="missing a Qall registry hash"):
            Qall._check_algorithm_compatibility(algo, make_resource())

    def test_compatibility_check_and_select_algorithm(self, monkeypatch):
        a1 = make_algorithm(name="tsp:1", algo_hash="h1")
        a2 = make_algorithm(name="tsp:2", algo_hash="h2")

        monkeypatch.setattr(qe, "list_algorithms", lambda: {"tsp": [a1, a2]})
        monkeypatch.setattr(
            Qall,
            "_check_algorithm_compatibility",
            lambda algo, res: SimpleNamespace(
                status=(algo.hash == "h2"), algorithm=algo
            ),
        )

        comps = Qall.compatibility_check("tsp", make_resource())
        assert len(comps) == 2
        assert Qall.select_algorithm(comps) is a2
        assert (
            Qall.select_algorithm([SimpleNamespace(status=False, algorithm=a1)]) is None
        )

    def test_compatibility_check_unknown_problem_raises(self, monkeypatch):
        monkeypatch.setattr(qe, "list_algorithms", lambda: {})
        with pytest.raises(LookupError, match="No registered algorithms found"):
            Qall.compatibility_check("maxcut", make_resource())


@pytest.mark.parametrize("method_name", ["login", "logout", "add", "delete"])
def test_unimplemented_methods_raise(method_name):
    method = getattr(Qall, method_name)
    with pytest.raises(NotImplementedError):
        method()
