from abc import ABC, abstractmethod
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object.algorithm import Algorithm
from yardstiq.object.compatibility import Compatibility


class StoreEngine(ABC):
    """A virtual class to represents Yardstiq backbone store engine"""

    name: str = None
    version : str = None

    @abstractmethod
    def find_resource(workflow_info: WorkflowInfo) -> Any:
        pass

    @abstractmethod
    def resource_summary(cls, resource: Any) -> list[tuple[str, str]]:
        pass

    def list_algorithms() -> dict[str, list[Algorithm]]:
        pass

    @abstractmethod
    def find_algorithm(workflow_info: WorkflowInfo, resource: Any) -> Algorithm:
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
    def list_workflows() -> list:
        pass

    @abstractmethod
    def login() -> bool:
        pass

    @abstractmethod
    def logout():
        pass
    