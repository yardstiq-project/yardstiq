from abc import ABC, abstractmethod, ABCMeta
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object import Algorithm, AlgorithmDef, ModuleDef
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.engine_type import EngineType
from yardstiq.object.engine_meta import EngineMeta



class StoreEngine(ABC, metaclass= EngineMeta):
    """A virtual class to represents Yardstiq backbone store engine"""

    type : EngineType
    name: str
    version : str

    @abstractmethod
    def list_algorithms() -> dict[str, list[Algorithm]]:
        pass

    @abstractmethod
    def add_algorithm(folder: str, algorithm: AlgorithmDef, requirement: list[str]) -> str:
        pass

    @abstractmethod
    def add_module(folder: str, module: ModuleDef, requirement: list[str]) -> str:
        pass    

    @abstractmethod
    def collect_constraints(hash : str) -> dict:
        pass

    @abstractmethod
    def compatibility_check(cls, problem: str, constraint: dict) -> list[Compatibility]:
        pass

    @abstractmethod
    def find_algorithm(workflow_info: WorkflowInfo, resource: Any) -> Algorithm:
        pass


