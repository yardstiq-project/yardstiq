from abc import ABC, abstractmethod
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object.algorithm import Algorithm
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.engine_type import EngineType

class RunnerEngine(ABC):
    """A virtual class to represents Yardstiq backbone runner engine"""

    type : EngineType
    name: str
    version : str


    @abstractmethod
    def find_resource(workflow_info: WorkflowInfo) -> Any:
        pass

    @abstractmethod
    def resource_summary(cls, resource: Any) -> list[tuple[str, str]]:
        pass

    @abstractmethod
    def compatibility_check(cls, problem: str, resource: Any) -> list[Compatibility]:
        pass

    @abstractmethod
    def select_algorithm(lst: list[Compatibility]) -> Compatibility:
        pass

    @abstractmethod
    def run(workflow_info: WorkflowInfo, algorithm: Algorithm, resource) -> Any:
        pass

    @abstractmethod
    def login(provider_name, **kwargs) -> bool:
        pass

    @abstractmethod
    def logout() -> str:
        pass

    @abstractmethod
    def check_algorithm_compatibility() -> Compatibility:
        pass

    @abstractmethod
    def __and__(self, other):
        pass
    