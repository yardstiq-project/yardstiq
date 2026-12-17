from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from yardstiq.object import AlgorithmDef
import yardstiq.store.qall.push_qall as pq


# --- Helpers ---


def make_algorithm_def(problem="tsp", version="solver:1.0", modules=None, kwargs=None):
    mods = modules or []
    return AlgorithmDef(
        name=f"{problem}:{version}",
        problem=problem,
        version=version,
        function=lambda _: mods,
        kwargs=kwargs if kwargs is not None else {"shots": 512},
    )


def make_module_def(name="step_one", version="1.0"):
    return SimpleNamespace(
        name=name,
        function=lambda x: x,
        version=version,
        tags=[],
        kwargs={},
        path=__file__,
    )


# --- Tests for push_algorithm_qall ---


class TestPushAlgorithmQall:
    def test_pushes_generated_algorithm_source_and_returns_root_hash(
        self, monkeypatch, tmp_path
    ):
        m1 = make_module_def(name="init_step", version="1.0")
        algo = make_algorithm_def(
            problem="maxcut",
            version="qaoa:1.0",
            modules=[m1],
            kwargs={"backend": "sim"},
        )

        captured_files = []
        captured_specs = []
        captured_push_calls = []

        def fake_create_source(modules, name, args):
            assert modules == [m1]
            assert name == algo.name
            assert args == {"backend": "sim"}
            return f"def {name}(config):\n    return (config, config)\n"

        class FakeWorkflowSpec:
            def __init__(self, file_path):
                self.file_path = file_path
                captured_specs.append(file_path)
                captured_files.append(Path(file_path).read_text(encoding="utf-8"))

        def fake_push_workflow_on_registry(
            workflow_spec, workflow_name, local_only, workflow_version
        ):
            captured_push_calls.append(
                {
                    "spec": workflow_spec,
                    "workflow_name": workflow_name,
                    "local_only": local_only,
                    "workflow_version": workflow_version,
                }
            )
            return ("v1", SimpleNamespace(root_hash="algo_root_hash_abc"))

        monkeypatch.setattr(pq, "create_source", fake_create_source)
        monkeypatch.setattr(pq, "WorkflowSpec", FakeWorkflowSpec)
        monkeypatch.setattr(
            pq, "push_workflow_on_registry", fake_push_workflow_on_registry
        )

        root_hash = pq.push_algorithm_qall(
            folder=str(tmp_path),
            algorithm=algo,
            requirement=["numpy", "scipy"],
        )

        assert root_hash == "algo_root_hash_abc"
        assert len(captured_files) == 1

        written_code = captured_files[0]
        assert written_code.startswith(
            "import qall\nimport qiskit\nimport numpy\nimport scipy\n\n"
        )
        assert f"def {algo.name}(config):" in written_code

        temp_path = Path(captured_specs[0])
        assert temp_path.parent == tmp_path.resolve()
        assert not temp_path.exists()

        assert captured_push_calls == [
            {
                "spec": captured_push_calls[0]["spec"],
                "workflow_name": "maxcut",
                "local_only": True,
                "workflow_version": "qaoa:1.0",
            }
        ]

    def test_handles_empty_requirement_list(self, monkeypatch, tmp_path):
        algo = make_algorithm_def(problem="vqe", version="1.0")
        written = []

        class FakeSpec:
            def __init__(self, file_path):
                self.file_path = file_path
                written.append(Path(file_path).read_text(encoding="utf-8"))

        monkeypatch.setattr(
            pq, "create_source", lambda mods, name, args: "# workflow\n"
        )
        monkeypatch.setattr(pq, "WorkflowSpec", FakeSpec)
        monkeypatch.setattr(
            pq,
            "push_workflow_on_registry",
            lambda **kwargs: ("latest", SimpleNamespace(root_hash="h_empty_req")),
        )

        res = pq.push_algorithm_qall(str(tmp_path), algo, requirement=[])

        assert res == "h_empty_req"
        assert written[0] == "import qall\nimport qiskit\n\n# workflow\n"


# --- Tests for push_module_qall ---


class TestPushModuleQall:
    def test_pushes_generated_task_source_and_returns_root_hash(
        self, monkeypatch, tmp_path
    ):
        mod = make_module_def(name="ansatz_builder", version="2.0")
        written = []
        push_kwargs = {}

        def fake_create_task(modules, entrypoint):
            assert modules == [mod]
            assert entrypoint is True
            return (
                "@qall.task(entrypoint=True)\ndef ansatz_builder(x):\n    return x\n\n"
            )

        class FakeSpec:
            def __init__(self, file_path):
                self.file_path = file_path
                written.append(Path(file_path).read_text(encoding="utf-8"))

        def fake_push(**kwargs):
            push_kwargs.update(kwargs)
            return ("tag_1", SimpleNamespace(root_hash="mod_root_hash_xyz"))

        monkeypatch.setattr(pq, "create_task", fake_create_task)
        monkeypatch.setattr(pq, "WorkflowSpec", FakeSpec)
        monkeypatch.setattr(pq, "push_workflow_on_registry", fake_push)

        root_hash = pq.push_module_qall(
            folder=str(tmp_path),
            module=mod,
            requirement=["networkx"],
        )

        assert root_hash == "mod_root_hash_xyz"
        assert len(written) == 1
        assert written[0].startswith(
            "import qall\nimport networkx\n\n@qall.task(entrypoint=True)"
        )
        assert push_kwargs["workflow_name"] == "ansatz_builder"
        assert push_kwargs["workflow_version"] == "2.0"
        assert push_kwargs["local_only"] is True
        assert push_kwargs["workflow_spec"].file_path.startswith(str(tmp_path))

    def test_raises_value_error_when_create_task_returns_none(
        self, monkeypatch, tmp_path
    ):
        mod = make_module_def(name="empty_mod", version="1.0")
        monkeypatch.setattr(pq, "create_task", lambda mods, ep: None)

        with pytest.raises(ValueError, match="create task didn't work"):
            pq.push_module_qall(str(tmp_path), mod, requirement=[])

    def test_propagates_registry_push_error(self, monkeypatch, tmp_path):
        mod = make_module_def(name="failing_mod", version="1.0")

        monkeypatch.setattr(pq, "create_task", lambda mods, ep: "# task\n")
        monkeypatch.setattr(pq, "WorkflowSpec", lambda p: p)
        monkeypatch.setattr(
            pq,
            "push_workflow_on_registry",
            MagicMock(side_effect=RuntimeError("Registry push failed")),
        )

        with pytest.raises(RuntimeError, match="Registry push failed"):
            pq.push_module_qall(str(tmp_path), mod, requirement=[])