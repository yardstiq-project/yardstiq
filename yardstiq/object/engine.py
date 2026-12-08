from abc import ABC, abstractmethod
from .workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object import Algorithm

class Engine(ABC):
    """A virtual class to represents Yardstiq backbone engine"""
    name: str = None

    @abstractmethod
    def find_resource(resource_name : str) -> Any:
        pass

    def list_algorithms() -> dict[str, list[Algorithm]]:
        pass

    @abstractmethod
    def find_algorithm(workflow_info : WorkflowInfo, resource : Any) -> Algorithm:
        pass

    @abstractmethod
    def compatibility_check()

    @abstractmethod
    def run(workflow: Any, resource) -> Any:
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

    @abstractmethod
    def add() -> str:
        pass

    @abstractmethod
    def delete() -> bool:
        pass
