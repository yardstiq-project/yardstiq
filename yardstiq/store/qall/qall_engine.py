import logging
from collections.abc import Collection
from enum import Enum
from typing import Any

from .push_qall import push_algorithm_qall, push_module_qall


from yardstiq.object import Algorithm, AlgorithmDef, ModuleDef
from ..store_engine import StoreEngine
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.object.engine_type import EngineType
from yardstiq.object.engine_type import EngineType

from .utils import _collect_constraints


class QallStore(StoreEngine):
    name: str = "qall"
    version = "1.0"
    type = EngineType.QALL_HASH

    @staticmethod
    def add_algorithm(folder: str, algorithm: AlgorithmDef, requirement: list[str]) -> str:
        return push_algorithm_qall(folder, algorithm, requirement, )

    @staticmethod
    def add_module(folder: str, module: ModuleDef, requirement: list[str]) -> str:
        return push_module_qall(folder, module, requirement)
    
    @staticmethod
    def collect_constraints(hash : str) -> dict:
        constraints: dict[str, Any] = {}
        _collect_constraints(hash, constraints)
        return constraints
    
