import logging
from collections.abc import Collection
from enum import Enum
from typing import Any

from qall.core import run as qall_run
from qall.core.daemon import push_artifact
from qall.core.workflow_run import WorkflowRunStatus
from qall.object.resource import ExecutionMode, Resource


from yardstiq.object import Algorithm
from ..store_engine import StoreEngine
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.object.engine_type import EngineType


class QallStore(StoreEngine):
    name: str = "qall"
    version = "1.0"
    type = EngineType.QALL_HASH

    @staticmethod
    def list_algorithms() -> dict[str, list[Algorithm]]:
        
        pass

    @staticmethod
    def add_algorithm() -> bool:
        pass

    @staticmethod
    def add_module() -> bool:
        pass    
    
    @staticmethod
    def compatibility_check(cls, problem: str, resource: Any) -> list[Compatibility]:
        pass
    
    @staticmethod
    def find_algorithm(workflow_info: WorkflowInfo, resource: Any) -> Algorithm:
        pass
    
    @classmethod
    def __and__(self, other) -> bool:
        if getattr(other, "type", None) == None:
            raise TypeError("Error: No type found for other engine")
        
        return self.type == other.type
