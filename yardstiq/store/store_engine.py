from abc import ABC, abstractmethod
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object.algorithm import Algorithm
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.engine_type import EngineType

class StoreEngine(ABC):
    """A virtual class to represents Yardstiq backbone store engine"""

    type : EngineType
    name: str
    version : str

    @abstractmethod
    def list_algorithms() -> dict[str, list[Algorithm]]:
        pass

    @abstractmethod
    def add_algorithm() -> bool:
        pass

    @abstractmethod
    def add_module() -> bool:
        pass    

    @abstractmethod
    def compatibility_check(cls, problem: str, resource: Any) -> list[Compatibility]:
        pass

    @abstractmethod
    def find_algorithm(workflow_info: WorkflowInfo, resource: Any) -> Algorithm:
        pass

    @abstractmethod
    def __and__(self, other) -> bool:
        pass
