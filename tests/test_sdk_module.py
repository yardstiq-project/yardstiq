from pathlib import Path
import pytest

from yardstiq.object.module import ModuleDef
from yardstiq.sdk.module import module


class TestModuleDecorator:
    @pytest.mark.parametrize("bad_version", ["", "   ", None, 42, ["1.0"]])
    def test_invalid_or_missing_version_raises_type_error(self, bad_version):
        with pytest.raises(
            TypeError, match="Module must provide a non-empty version string"
        ):
            module(name="encoder", version=bad_version)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_name", ["", "   ", 123, ["mod"]])
    def test_invalid_explicit_name_raises_type_error(self, bad_name):
        with pytest.raises(
            TypeError, match="Module 'name' must be a non-empty string when provided"
        ):
            module(name=bad_name, version="1.0")  # type: ignore[arg-type]

    def test_bare_decorator_without_parentheses_raises_type_error(self):
        with pytest.raises(
            TypeError, match="Decorator @module must be called with arguments"
        ):

            @module  # type: ignore[arg-type]
            def raw_fn():
                return 1

    def test_empty_parentheses_without_version_raises_type_error(self):
        with pytest.raises(
            TypeError, match="Module must provide a non-empty version string"
        ):

            @module()
            def raw_fn():
                return 1

    def test_module_without_version_even_with_tags_raises_type_error(self):
        with pytest.raises(
            TypeError, match="Module must provide a non-empty version string"
        ):

            @module(tags=["cpu", "preprocessing"], retries=3)
            def normalize_graph(edges):
                return edges

    def test_module_with_version_defaults_name_to_function_name(self):
        @module(version="1.0", tags=["cpu", "preprocessing"], retries=3)
        def build_hamiltonian(n_qubits: int):
            return n_qubits * 2

        assert isinstance(build_hamiltonian, ModuleDef)
        assert build_hamiltonian.name == "build_hamiltonian"
        assert build_hamiltonian.version == "1.0"
        assert build_hamiltonian.tags == ["cpu", "preprocessing"]
        assert build_hamiltonian.kwargs == {"retries": 3}
        assert build_hamiltonian.function(4) == 8

    def test_module_with_all_explicit_arguments(self):
        @module(
            name="custom_ansatz",
            tags=["qpu", "variational"],
            version="2.1",
            min_qubits=8,
            qpu_modality="superconducting",
        )
        def ansatz_fn(theta):
            return theta

        assert isinstance(ansatz_fn, ModuleDef)
        assert ansatz_fn.name == "custom_ansatz"
        assert ansatz_fn.version == "2.1"
        assert ansatz_fn.tags == ["qpu", "variational"]
        assert ansatz_fn.kwargs == {
            "min_qubits": 8,
            "qpu_modality": "superconducting",
        }
        assert ansatz_fn.path is not None
        assert Path(ansatz_fn.path).resolve() == Path(__file__).resolve()

    def test_default_tags_list_is_isolated_across_decorated_modules(self):
        @module(version="1.0")
        def step_a():
            return "a"

        @module(version="1.0")
        def step_b():
            return "b"

        # Mutating one module's tags list must not leak into other modules
        step_a.tags.append("mutated")
        assert step_b.tags == []
