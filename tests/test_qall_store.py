from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from yardstiq.object.engine_type import EngineType
import yardstiq.store.qall.qall_engine as qse
import yardstiq.store.qall.utils as qsu
from yardstiq.store.qall.qall_engine import QallStore


@pytest.fixture(autouse=True)
def clear_block_registry_cache():
    qsu._get_block_registry.cache_clear()
    yield
    qsu._get_block_registry.cache_clear()


class TestQallStore:
    def test_store_metadata(self):
        assert QallStore.name == "qall"
        assert QallStore.version == "1.0"
        assert QallStore.type == EngineType.QALL_HASH

    def test_add_algorithm_delegates_to_push_algorithm_qall(self, monkeypatch):
        mock_push = MagicMock(return_value="algo_hash_001")
        monkeypatch.setattr(qse, "push_algorithm_qall", mock_push)

        dummy_algo = SimpleNamespace(name="tsp:1.0")
        res = QallStore.add_algorithm("/tmp/folder", dummy_algo, ["scipy"])

        assert res == "algo_hash_001"
        mock_push.assert_called_once_with("/tmp/folder", dummy_algo, ["scipy"])

    def test_add_module_delegates_to_push_module_qall(self, monkeypatch):
        mock_push = MagicMock(return_value="mod_hash_001")
        monkeypatch.setattr(qse, "push_module_qall", mock_push)

        dummy_mod = SimpleNamespace(name="prep")
        res = QallStore.add_module("/tmp/folder", dummy_mod, ["qiskit"])

        assert res == "mod_hash_001"
        mock_push.assert_called_once_with("/tmp/folder", dummy_mod, ["qiskit"])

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
                children={"loop": "root"},  # Cycle intentionnel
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
        monkeypatch.setattr(qsu, "BlockRegistry", lambda: mock_registry)

        constraints = QallStore.collect_constraints("root")

        assert constraints == {
            "min_qubits": 16,
            "max_depth": 50,
            "qpu_gateset": ["cx", "h", "rz"],
        }
        assert mock_registry.get_node_from_local.call_count == 3