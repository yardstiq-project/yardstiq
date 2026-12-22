import logging
from collections.abc import Collection
from enum import Enum
from pathlib import Path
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
    def _resolve_folder(source: str | Path) -> str:
        f_p = Path(source)
        if f_p.is_dir() or (not f_p.exists() and not f_p.suffix):
            return str(f_p)
        return str(f_p.parent)

    @staticmethod
    def add_algorithm(source: str, algorithm: AlgorithmDef, requirement: list[str]) -> str:
        return push_algorithm_qall(QallStore._resolve_folder(source), algorithm, requirement)

    @staticmethod
    def add_module(source: str, module: ModuleDef, requirement: list[str]) -> str:
        return push_module_qall(QallStore._resolve_folder(source), module, requirement)

    @staticmethod
    def collect_constraints(hash : str) -> dict:
        constraints: dict[str, Any] = {}
        _collect_constraints(hash, constraints)
        return constraints
    
