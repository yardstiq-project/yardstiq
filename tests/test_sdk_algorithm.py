from pathlib import Path
import pytest

from yardstiq.object import AlgorithmDef, Module
from yardstiq.object.engine_type import EngineType
from yardstiq.sdk.algorithm import algorithm


def make_module(name: str = "m", version: str = "1.0.0") -> Module:
    """Helper fournissant les champs obligatoires de la nouvelle dataclass Module."""
    return Module(
        name=name,
        version=version,
        id=f"id-{name}",
        hash=f"hash-{name}",
        constraints={},
        storage=EngineType.QALL_HASH.value,
    )


class TestAlgorithmDecorator:
    @pytest.mark.parametrize("bad_version", ["", "   ", None, 123, ["1.0"]])
    def test_invalid_version_raises_type_error(self, bad_version):
        with pytest.raises(TypeError, match="non-empty version string"):
            algorithm(problem="tsp", version=bad_version)  # type: ignore[arg-type]

    def test_valid_decoration_creates_algorithm_def_and_preserves_metadata(self):
        m1 = make_module(name="prep", version="1.0.0")
        m2 = make_module(name="solve", version="1.0.0")

        @algorithm(problem="maxcut", version="1.2", author="alice", shots=1024)
        def qaoa_pipeline(scale: int) -> list[Module]:
            return [m1, m2] if scale > 0 else [m1]

        assert isinstance(qaoa_pipeline, AlgorithmDef)
        assert qaoa_pipeline.problem == "maxcut"
        assert qaoa_pipeline.name == "maxcut:qaoa_pipeline:1.2"
        assert qaoa_pipeline.version == "qaoa_pipeline:1.2"
        assert qaoa_pipeline.kwargs == {"author": "alice", "shots": 1024}

        # functools.wraps allows AlgorithmDef.path to resolve back to this test file
        assert qaoa_pipeline.path is not None
        assert Path(qaoa_pipeline.path).resolve() == Path(__file__).resolve()

        # Calling the AlgorithmDef executes the wrapped function and validates output
        assert qaoa_pipeline(1) == [m1, m2]
        assert qaoa_pipeline(0) == [m1]

    @pytest.mark.parametrize(
        "bad_return",
        [
            [],  # Empty list must be rejected
            None,
            "not_a_list",
            (make_module(name="m", version="1.0"),),  # Tuple instead of list
            [make_module(name="m", version="1.0"), "invalid_element"],  # Mixed list
            [{"name": "m"}],  # Dict instead of Module instance
        ],
    )
    def test_empty_or_non_module_list_return_raises_type_error(self, bad_return):
        @algorithm(problem="tsp", version="1.0")
        def broken_algo():
            return bad_return

        with pytest.raises(
            TypeError,
            match="Algorithm 'broken_algo' must return a list containing Module instances",
        ):
            broken_algo()