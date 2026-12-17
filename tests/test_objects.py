from dataclasses import MISSING, FrozenInstanceError, fields
import functools
import pytest
import typer

import yardstiq.object.instance as instance_mod
from yardstiq.object.algorithm import Algorithm, AlgorithmDef
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.config import Config
from yardstiq.object.dataset import Dataset
from yardstiq.object.engine_type import EngineType
from yardstiq.object.instance import Instance
from yardstiq.object.module import Module, ModuleDef
from yardstiq.object.resource_info import (
    PricingInfo,
    ResourceInfo,
    ResourceMeta,
    ResourceSpecs,
)
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.runner.runner_engine import RunnerEngine
from yardstiq.store.store_engine import StoreEngine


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


def _build_algorithm(**overrides) -> Algorithm:
    """Construit un Algorithm valide avec tous les champs requis."""
    defaults = {
        "name": "tsp:1.0.0",
        "problem": "tsp",
        "version": "1.0.0",
        "hash": "hash_123",
        "id": "uuid_123",
        "constraints": {},
        "storage": EngineType.QALL_HASH.value,
    }
    valid_names = {f.name for f in fields(Algorithm)}
    kwargs = {k: v for k, v in defaults.items() if k in valid_names}
    kwargs.update(overrides)
    return Algorithm(**kwargs)


def _build_module(**overrides) -> Module:
    """Construit un Module valide avec id, hash, constraints et storage."""
    defaults = {
        "name": "prep_state",
        "version": "1.0.0",
        "id": None,
        "hash": None,
        "constraints": {},
        "storage": EngineType.QALL_HASH.value,
    }
    valid_names = {f.name for f in fields(Module)}
    kwargs = {k: v for k, v in defaults.items() if k in valid_names}
    kwargs.update(overrides)
    return Module(**kwargs)


# --- 1. algorithm.py ---


class TestAlgorithmObjects:
    def test_algorithm_def_creation_call_and_immutability(self):
        algo_def = AlgorithmDef(
            name="qaoa_maxcut",
            problem="maxcut",
            version="1.0",
            function=sample_callable,
        )

        assert algo_def.kwargs == {}
        assert algo_def(3, y=4) == 7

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

        assert algo_def.path is not None
        assert algo_def.path.endswith("test_objects.py")
        assert algo_def("run") == "ok:run"

    def test_algorithm_def_path_falls_back_to_co_filename_on_exec(self):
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
        algo = _build_algorithm()

        assert algo.name == "tsp:1.0.0"
        assert algo.problem == "tsp"
        assert algo.version == "1.0.0"
        assert algo.hash == "hash_123"
        assert algo.id == "uuid_123"
        assert algo.constraints == {}
        assert algo.storage == EngineType.QALL_HASH.value

        with pytest.raises(FrozenInstanceError):
            algo.hash = "new_hash"  # type: ignore[misc]


# --- 2. compatibility.py ---


class TestCompatibility:
    def test_compatibility_creation_and_frozen(self):
        algo = _build_algorithm(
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


# --- 5. store_engine.py, runner_engine.py & resource_info.py ---


class TestEngineABCsAndResourceInfo:
    @pytest.mark.parametrize("base_cls", [StoreEngine, RunnerEngine])
    def test_abstract_engines_cannot_be_instantiated_directly(self, base_cls):
        if getattr(base_cls, "__abstractmethods__", None):
            with pytest.raises(TypeError):
                base_cls()  # type: ignore[abstract]

    @pytest.mark.parametrize("base_cls", [StoreEngine, RunnerEngine])
    def test_concrete_subclass_implementing_all_abstract_methods_succeeds(
        self, base_cls
    ):
        abstract_methods = getattr(base_cls, "__abstractmethods__", frozenset())
        namespace = {
            "name": "dummy",
            "version": "1.0",
            "type": EngineType.QALL_HASH,
            **{m: (lambda self, *a, **kw: None) for m in abstract_methods},
        }
        ConcreteCls = type(f"Concrete{base_cls.__name__}", (base_cls,), namespace)
        inst = ConcreteCls()
        assert inst.name == "dummy"
        assert inst.type == EngineType.QALL_HASH

    def test_resource_info_dataclasses(self):
        meta = ResourceMeta(
            name="qpu_1",
            id="id_1",
            provider="scaleway",
            availability="available",
            description="Test QPU",
            region="par-1",
        )
        pricing = PricingInfo(currency="EUR", content={"price_per_hour": 10.0})
        specs = ResourceSpecs(
            model_name="Garnet",
            type="physical",
            qubits_count=20,
            modality="gate_based",
            technology="superconducting",
            topology="square",
            shot_limit=10000,
            ops_limit=2000,
            mcm=False,
            reset=True,
            bookable=True,
            gateset=["cz", "prx"],
        )
        res_info = ResourceInfo(info=meta, pricing=pricing, qpu_specs=specs)

        assert res_info.info.name == "qpu_1"
        assert res_info.pricing.currency == "EUR"
        assert res_info.qpu_specs.qubits_count == 20


# --- 6. instance.py ---


class TestInstance:
    @pytest.mark.parametrize("problem", ["maxcut", "tsp", "vqe"])
    def test_instance_creation(self, problem, monkeypatch):
        # Si Instance interroge désormais la DB (ex: list_algorithms) pour valider le problème, on la mocke
        if hasattr(instance_mod, "list_algorithms"):
            monkeypatch.setattr(
                instance_mod,
                "list_algorithms",
                lambda: {"maxcut": [object()], "tsp": [object()], "vqe": [object()]},
            )
        inst = Instance(problem=problem, dataset="uri://dataset_01")
        assert inst.problem == problem
        assert inst.dataset == "uri://dataset_01"

    def test_instance_is_frozen(self, monkeypatch):
        if hasattr(instance_mod, "list_algorithms"):
            monkeypatch.setattr(
                instance_mod, "list_algorithms", lambda: {"maxcut": [object()]}
            )
        inst = Instance(problem="maxcut", dataset="ds_1")
        with pytest.raises(FrozenInstanceError):
            inst.problem = "tsp"  # type: ignore[misc]


# --- 7. module.py ---


class TestModuleObjects:
    def test_module_creation_and_immutability(self):
        m1 = _build_module(name="prep_state", version="1.0.0")
        m2 = _build_module(
            name="measure",
            version="1.0.0",
            tags=["qpu"],
            id="u1",
            hash="h1",
            constraints={"min_qubits": 4},
            storage=EngineType.QALL_HASH.value,
        )

        assert m1.tags == []
        assert m1.id is None
        assert m1.hash is None
        assert m1.constraints == {}
        assert m2.tags == ["qpu"]
        assert m2.id == "u1"
        assert m2.hash == "h1"
        assert m2.constraints == {"min_qubits": 4}
        assert m2.storage == EngineType.QALL_HASH.value

        with pytest.raises(FrozenInstanceError):
            m1.name = "other"  # type: ignore[misc]

    def test_module_def_metadata_path_and_call(self):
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
        assert mod_def(10, y=5) == 15


# --- 8. workflow.py ---


class TestWorkflowObjects:
    def test_workflow_info_and_workflow_run(self, monkeypatch):
        if hasattr(instance_mod, "list_algorithms"):
            monkeypatch.setattr(
                instance_mod, "list_algorithms", lambda: {"vqe": [object()]}
            )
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