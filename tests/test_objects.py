from dataclasses import FrozenInstanceError
import functools
import pytest
import typer

from yardstiq.object.algorithm import Algorithm, AlgorithmDef
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.config import Config
from yardstiq.object.dataset import Dataset
from yardstiq.store.store_engine import Engine
from yardstiq.object.instance import PROBLEM_LIST, Instance
from yardstiq.object.module import Module, ModuleDef
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun


def sample_callable(x: int, y: int = 1) -> int:
    return x + y


def sample_decorator(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)

    return wrapper


@sample_decorator
def wrapped_callable(val: str) -> str:
    return f"ok:{val}"


# --- 1. algorithm.py ---


class TestAlgorithmObjects:
    def test_algorithm_def_creation_call_and_immutability(self):
        algo_def = AlgorithmDef(
            name="qaoa_maxcut",
            problem="maxcut",
            version="1.0",
            function=sample_callable,
        )

        # Default kwargs should be an empty dict and isolated across instances
        assert algo_def.kwargs == {}
        assert algo_def(3, y=4) == 7

        # Frozen dataclass must reject attribute mutation
        with pytest.raises(FrozenInstanceError):
            algo_def.version = "2.0"  # type: ignore[misc]

    def test_algorithm_def_path_unwraps_decorated_function(self):
        algo_def = AlgorithmDef(
            name="wrapped_algo",
            problem="tsp",
            version="0.1",
            function=wrapped_callable,
            kwargs={"shots": 100},
        )

        # Path should resolve to this test file even when decorated with functools.wraps
        assert algo_def.path is not None
        assert algo_def.path.endswith("test_objects.py")
        assert algo_def("run") == "ok:run"

    def test_algorithm_def_path_falls_back_to_co_filename_on_exec(self):
        # Dynamically compiled function has no physical source file on disk
        namespace: dict = {}
        code_obj = compile(
            "def dyn_fn(x):\n    return x * 2\n", "<dynamic_algo>", "exec"
        )
        exec(code_obj, namespace)

        algo_def = AlgorithmDef(
            name="dyn",
            problem="vqe",
            version="1.0",
            function=namespace["dyn_fn"],
        )

        assert algo_def.path == "<dynamic_algo>"
        assert algo_def(5) == 10

    def test_algorithm_dataclass(self):
        algo = Algorithm(
            name="tsp:1.0.0",
            problem="tsp",
            version="1.0.0",
            hash="hash_123",
            id="uuid_123",
        )

        assert algo.name == "tsp:1.0.0"
        assert algo.problem == "tsp"
        assert algo.version == "1.0.0"
        assert algo.hash == "hash_123"
        assert algo.id == "uuid_123"

        with pytest.raises(FrozenInstanceError):
            algo.hash = "new_hash"  # type: ignore[misc]


# --- 2. compatibility.py ---


class TestCompatibility:
    def test_compatibility_creation_and_frozen(self):
        algo = Algorithm(
            name="vqe:1.0", problem="vqe", version="1.0", hash="h1", id="id1"
        )
        constraints = {"min_qubits": ("4", "20", "[bold green]OK[/bold green]")}

        comp = Compatibility(
            name="vqe:1.0",
            hash="h1",
            status=True,
            constraints=constraints,
            algorithm=algo,
        )

        assert comp.status is True
        assert comp.algorithm is algo
        assert comp.constraints["min_qubits"][0] == "4"

        with pytest.raises(FrozenInstanceError):
            comp.status = False  # type: ignore[misc]


# --- 3. config.py ---


class TestConfig:
    def test_config_defaults_and_dict_isolation(self):
        c1 = Config()
        c2 = Config()

        assert c1.qpu is None
        assert c1.max_shot == 10000
        assert c1.max_duration == 10000
        assert c1.max_cost == 200
        assert c1.max_iteration == 3
        assert c1.max_depth == 10
        assert c1.compilation_parameters == {}
        assert c1.compilation_parameters is not c2.compilation_parameters

    def test_from_dict_parses_kebab_case_and_casts_integers(self):
        raw_data = {
            "qpu": "ibm_brisbane",
            "max-shot": "5000",
            "max_duration": "120",
            "max-cost": 50,
            "max-iteration": "10",
            "max_depth": 25,
            "compilation-parameters": {"optimization_level": 3},
        }

        cfg = Config.from_dict(raw_data)

        assert cfg.qpu == "ibm_brisbane"
        assert cfg.max_shot == 5000
        assert cfg.max_duration == 120
        assert cfg.max_cost == 50
        assert cfg.max_iteration == 10
        assert cfg.max_depth == 25
        assert cfg.compilation_parameters == {"optimization_level": 3}

    def test_from_dict_warns_and_ignores_unsupported_keys(self):
        with pytest.warns(
            UserWarning, match="Passed config parameter is not supported: unknown_param"
        ):
            cfg = Config.from_dict({"max-shot": 250, "unknown-param": "ignored"})

        assert cfg.max_shot == 250
        assert not hasattr(cfg, "unknown_param")

    def test_from_dict_raises_bad_parameter_on_invalid_integer(self):
        with pytest.raises(
            typer.BadParameter, match="Config parameter max_shot must be an integer"
        ):
            Config.from_dict({"max-shot": "not_an_int"})


# --- 4. dataset.py ---


class TestDataset:
    def test_dataset_stores_arbitrary_content(self):
        payload = {"graph_edges": [(0, 1), (1, 2)]}
        ds = Dataset(
            name="karate_club", hash="ds_hash", version="1.0.0", content=payload
        )

        assert ds.name == "karate_club"
        assert ds.hash == "ds_hash"
        assert ds.version == "1.0.0"
        assert ds.content == payload

        with pytest.raises(FrozenInstanceError):
            ds.version = "2.0.0"  # type: ignore[misc]


# --- 5. engine.py ---


class TestEngineABC:
    def test_engine_cannot_be_instantiated_directly(self):
        with pytest.raises(TypeError):
            Engine()  # type: ignore[abstract]

    def test_incomplete_engine_subclass_cannot_be_instantiated(self):
        class PartialEngine(Engine):
            def find_resource(self, workflow_info):
                return None

        with pytest.raises(TypeError):
            PartialEngine()  # type: ignore[abstract]

    def test_complete_engine_subclass_can_be_instantiated(self):
        class DummyEngine(Engine):
            name = "dummy"

            def find_resource(self, workflow_info):
                return "res"

            def resource_summary(self, resource):
                return [("Name:", str(resource))]

            def find_algorithm(self, workflow_info, resource):
                return None

            def compatibility_check(self, problem, resource):
                return []

            def select_algorithm(self, lst):
                return None

            def run(self, workflow_info, algorithm, resource):
                return "done"

            def list_workflows(self):
                return []

            def login(self):
                return True

            def logout(self):
                return None

            def add(self):
                return "added"

            def delete(self):
                return True

        eng = DummyEngine()
        assert eng.name == "dummy"
        assert eng.find_resource(None) == "res"
        # Concrete no-op method defined on Engine base class
        assert Engine.list_algorithms() is None


# --- 6. instance.py ---


class TestInstance:
    @pytest.mark.parametrize("problem", PROBLEM_LIST)
    def test_supported_problems_succeed(self, problem):
        inst = Instance(problem=problem, dataset="uri://dataset_01")
        assert inst.problem == problem
        assert inst.dataset == "uri://dataset_01"

    def test_unsupported_problem_raises_typer_bad_parameter(self):
        with pytest.raises(typer.BadParameter, match="problem shor is not supported"):
            Instance(problem="shor", dataset="uri://dataset_01")

    def test_instance_is_frozen(self):
        inst = Instance(problem="maxcut", dataset="ds_1")
        with pytest.raises(FrozenInstanceError):
            inst.problem = "tsp"  # type: ignore[misc]


# --- 7. module.py ---


class TestModuleObjects:
    def test_module_defaults_and_immutability(self):
        m1 = Module(name="prep_state", version="1.0.0")
        m2 = Module(name="measure", version="1.0.0", tags=["qpu"], id="u1", hash="h1")

        assert m1.tags == []
        assert m1.id is None
        assert m1.hash is None
        assert m2.tags == ["qpu"]
        assert m2.id == "u1"
        assert m2.hash == "h1"

        with pytest.raises(FrozenInstanceError):
            m1.name = "other"  # type: ignore[misc]

    def test_module_def_metadata_and_path(self):
        mod_def = ModuleDef(
            name="adder",
            function=sample_callable,
            version="0.2",
            tags=["cpu"],
            kwargs={"cpus": 2},
        )

        assert mod_def.name == "adder"
        assert mod_def.version == "0.2"
        assert mod_def.tags == ["cpu"]
        assert mod_def.kwargs == {"cpus": 2}
        assert mod_def.path is not None
        assert mod_def.path.endswith("test_objects.py")

    def test_module_def_call_behavior(self):
        """
        NOTE: In module.py, ModuleDef.__call__ currently invokes `self.func(...)`
        instead of `self.function(...)`, raising an AttributeError.
        Once `self.func` is fixed to `self.function` in module.py, replace the
        `pytest.raises(AttributeError)` block below with:
            assert mod_def(10, y=5) == 15
        """
        mod_def = ModuleDef(
            name="adder",
            function=sample_callable,
            version="0.2",
        )

        assert mod_def(10, y=5) == 15


# --- 8. workflow.py ---


class TestWorkflowObjects:
    def test_workflow_info_and_workflow_run(self):
        inst = Instance(problem="vqe", dataset="h2_molecule")
        cfg = Config(qpu="local_sim", max_shot=1024)

        wf_info = WorkflowInfo(
            instance=inst,
            config=cfg,
            local=True,
            classic_local=False,
        )

        assert wf_info.instance is inst
        assert wf_info.config is cfg
        assert wf_info.local is True
        assert wf_info.classic_local is False

        mock_qall_wf_run = object()
        wf_run = WorkflowRun(
            workflow=wf_info,
            version="1.0.0",
            result=(mock_qall_wf_run, [{"energy": -1.137}]),
        )

        assert wf_run.workflow is wf_info
        assert wf_run.version == "1.0.0"
        assert wf_run.result[0] is mock_qall_wf_run
        assert wf_run.result[1] == [{"energy": -1.137}]

        with pytest.raises(FrozenInstanceError):
            wf_run.version = "1.0.1"  # type: ignore[misc]
