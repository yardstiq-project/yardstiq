from abc import ABC, abstractmethod
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object.algorithm import Algorithm
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.engine_type import EngineType
from yardstiq.object.engine_meta import EngineMeta
from yardstiq.object.resource_info import ResourceInfo

class RunnerEngine(ABC,  metaclass= EngineMeta):
    """A virtual class to represents Yardstiq backbone runner engine"""

    type : EngineType
    name: str
    version : str

    @abstractmethod
    def find_resource(workflow_info: WorkflowInfo) -> tuple[Any, dict]:
        pass

    @abstractmethod
    def resource_summary(cls, resource: Any) -> list[tuple[str, str]]:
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
    def list_provider_resources(local : bool) -> list:
        pass

    @abstractmethod
    def resource_info(resource: Any) -> ResourceInfo:
        pass

    @abstractmethod
    def list_resource_info(lst: list[Any]) -> list[ResourceInfo]:
        pass
