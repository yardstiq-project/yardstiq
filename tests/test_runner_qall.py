from enum import Enum
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from qall.core.workflow_run import WorkflowRunStatus
from qall.object.resource import ExecutionMode

import yardstiq.runner.qall.qall_runner as qr
from yardstiq.runner.qall.qall_runner import QallRunner


class DummyEnum(Enum):
    SUPERCONDUCTING = "superconducting"
    ONLINE = "available"
    PHYSICAL = "physical"
    HEAVY_HEX = "heavy-hex"
    TRANSMON = "transmon"


@pytest.fixture(autouse=True)
def clear_lru_caches():
    if hasattr(qr._get_local_provider, "cache_clear"):
        qr._get_local_provider.cache_clear()
    yield
    if hasattr(qr._get_local_provider, "cache_clear"):
        qr._get_local_provider.cache_clear()


def make_resource(
    name="qpu_alpha",
    res_id="res-001",
    available_qubits=20,
    max_shots=10_000,
    max_ops=5_000,
    modality=DummyEnum.SUPERCONDUCTING,
    gateset=None,
    mcm_support=True,
    reset_support=False,
    topology=DummyEnum.HEAVY_HEX,
    technology=DummyEnum.TRANSMON,
    price_per_hour=12.5,
):
    qpu = SimpleNamespace(
        provider="ibm",
        model_name="Heron",
        type=DummyEnum.PHYSICAL,
        modality=modality,
        available_qubits=available_qubits,
        max_shots=max_shots,
        max_ops=max_ops,
        gateset=gateset if gateset is not None else ["cx", "rz", "sx"],
        mcm_support=mcm_support,
        reset_support=reset_support,
        bookable=True,
        topology=topology,
        technology=technology,
    )
    price = SimpleNamespace(
        price_per_hour=price_per_hour,
        price_per_shot=0.0,
        price_per_circuit=0.0,
        currency="EUR",
    )
    return SimpleNamespace(
        id=res_id,
        name=name,
        provider="scaleway",
        region="par-1",
        description="Test QPU",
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


class TestResourcesAndInfo:
    def test_check_availability_success_and_errors(self):
        r1 = make_resource(name="qpu_1")
        r2 = make_resource(name="qpu_2")
        r1_dup = make_resource(name="qpu_1")

        assert QallRunner._check_availability("qpu_1", [r1, r2]) is r1

        with pytest.raises(LookupError, match="Hardware 'unknown' not found"):
            QallRunner._check_availability("unknown", [r1, r2])

        with pytest.raises(ValueError, match="Multiple resources"):
            QallRunner._check_availability("qpu_1", [r1, r1_dup])

    def test_get_resources_local_and_remote(self, monkeypatch):
        expected = [make_resource()]
        mock_local = MagicMock()
        mock_local.list_quantum_resources.return_value = expected
        monkeypatch.setattr(qr, "_get_local_provider", lambda: mock_local)

        assert QallRunner._get_resources(local=True) == expected
        mock_local.list_quantum_resources.assert_called_once()

        mock_remote = MagicMock()
        mock_remote.list_quantum_resources.return_value = expected
        monkeypatch.setattr(qr, "log_to_provider", lambda: mock_remote)
        assert QallRunner._get_resources(local=False) == expected

        monkeypatch.setattr(qr, "log_to_provider", lambda: None)
        with pytest.raises(ConnectionError, match="Provider client is required"):
            QallRunner._get_resources(local=False)

    def test_find_resource_returns_resource_and_constraints_dict(self, monkeypatch):
        r1 = make_resource(name="target_qpu", available_qubits=32, max_shots=5000)
        monkeypatch.setattr(QallRunner, "_get_resources", lambda local: [r1])

        wf = make_workflow_info(local=True, qpu="target_qpu")
        found_res, constraints = QallRunner.find_resource(wf)

        assert found_res is r1
        assert constraints["min_qubits"] == 32
        assert constraints["min_shots"] == 5000
        assert constraints["qpu_modality"] == "superconducting"
        assert constraints["qpu_gateset"] == ["cx", "rz", "sx"]

    def test_resource_summary_formatting(self):
        res = make_resource(
            name="qpu_alpha",
            res_id="id-99",
            available_qubits=32,
            max_shots=2000,
            max_ops=500,
        )
        summary = dict(QallRunner.resource_summary(res))

        assert "[bold]qpu_alpha[/bold]" in summary["Name:"]
        assert "scaleway (par-1) — QPU backend: ibm" == summary["Provider / Region:"]
        assert "physical / superconducting" == summary["Type / Modality:"]
        assert "32 qubits | 2,000 max shots | 500 max ops" == summary["Capacity:"]
        assert "available" in summary["Availability:"]
        assert "12.50 EUR/h" in summary["Availability:"]

    def test_resource_info_and_list_resource_info(self):
        paid_res = make_resource(name="qpu_paid", price_per_hour=25.0)
        free_res = make_resource(name="qpu_free", price_per_hour=0.0)

        infos = QallRunner.list_resource_info([paid_res, free_res])
        assert len(infos) == 2

        assert infos[0].info.name == "qpu_paid"
        assert infos[0].pricing.content == {"price_per_hour": 25.0}
        assert infos[0].qpu_specs.qubits_count == 20
        assert infos[0].qpu_specs.type == "physical"

        assert infos[1].info.name == "qpu_free"
        assert infos[1].pricing.content == {}


class TestExecutionAndSelection:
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

        monkeypatch.setattr(QallRunner, "_run_algorithm_hash", fake_run_hash)

        out = QallRunner.run(wf, algo, res)
        assert captured["mode"] == expected_mode
        assert out.result[1] == {"output": 42}

    def test_run_raises_on_empty_or_failed_result(self, monkeypatch):
        monkeypatch.setattr(
            QallRunner,
            "_run_algorithm_hash",
            lambda *_: SimpleNamespace(result=("only_one_item",)),
        )
        with pytest.raises(RuntimeError, match="empty or malformed result"):
            QallRunner.run(make_workflow_info(), make_algorithm(), make_resource())

        failed_wf = SimpleNamespace(status="FAILED")
        monkeypatch.setattr(
            QallRunner,
            "_run_algorithm_hash",
            lambda *_: SimpleNamespace(result=(failed_wf, None)),
        )
        with pytest.raises(RuntimeError, match="finished with status 'FAILED'"):
            QallRunner.run(make_workflow_info(), make_algorithm(), make_resource())

    def test_run_algorithm_hash_success_and_artifact_fallback(
        self, monkeypatch, caplog
    ):
        monkeypatch.setattr(qr, "push_artifact", lambda payload: "art_hash_999")
        mock_qall_run = MagicMock(return_value=("wf_obj", "data"))
        monkeypatch.setattr(qr, "qall_run", mock_qall_run)
        monkeypatch.setattr(
            qr,
            "WorkflowRun",
            lambda wf, version, result: SimpleNamespace(
                wf=wf, version=version, result=result
            ),
        )

        wf = make_workflow_info(dataset="my_dataset")
        algo = make_algorithm(version="2.1.0", algo_hash="entry_hash")
        res = make_resource(name="qpu_x")

        wf_run = QallRunner._run_algorithm_hash(algo, res, wf, ExecutionMode.local)
        mock_qall_run.assert_called_once_with(
            entrypoint_hash="entry_hash",
            allowed_qpus=["qpu_x"],
            execution_mode=ExecutionMode.local,
            run_input_artifact_hash="art_hash_999",
        )
        assert wf_run.version == "2.1.0"

        # Fallback lorsque le daemon échoue sur push_artifact
        def failing_push(_):
            raise ConnectionError("Daemon unreachable")

        monkeypatch.setattr(qr, "push_artifact", failing_push)
        QallRunner._run_algorithm_hash(algo, res, wf, ExecutionMode.remote)
        assert "Failed to push dataset" in caplog.text
        assert mock_qall_run.call_args.kwargs["run_input_artifact_hash"] is None

    def test_run_algorithm_hash_missing_hash_raises(self):
        algo = make_algorithm(algo_hash="")
        with pytest.raises(ValueError, match="has no registered hash"):
            QallRunner._run_algorithm_hash(
                algo, make_resource(), make_workflow_info(), ExecutionMode.local
            )

    def test_select_algorithm(self):
        a1 = make_algorithm(name="a1")
        a2 = make_algorithm(name="a2")
        comps = [
            SimpleNamespace(status=False, algorithm=a1),
            SimpleNamespace(status=True, algorithm=a2),
        ]
        assert QallRunner.select_algorithm(comps) is a2
        assert QallRunner.select_algorithm([comps[0]]) is None


class TestProviderAuth:
    def test_login_and_logout(self, monkeypatch):
        mock_login = MagicMock(return_value=True)
        mock_logout = MagicMock(return_value="scaleway")
        monkeypatch.setattr(qr, "login_provider", mock_login)
        monkeypatch.setattr(qr, "logout_provider", mock_logout)

        assert QallRunner.login("scaleway", credentials={"api_key": "secret"}) is True
        mock_login.assert_called_once_with("scaleway", credentials={"api_key": "secret"})

        assert QallRunner.logout() == "scaleway"
        mock_logout.assert_called_once_with()