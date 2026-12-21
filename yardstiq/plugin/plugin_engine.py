from abc import ABC, abstractmethod, ABCMeta
from yardstiq.object.workflow import WorkflowRun, WorkflowInfo
from typing import Any
from yardstiq.object import Algorithm, AlgorithmDef, ModuleDef
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.engine_type import EngineType
from yardstiq.object.engine_meta import EngineMeta

class PluginEngine(ABC):
    """A virtual class to represents Yardstiq backbone plugin engine"""

    type : EngineType
    name: str
    version : str

    @abstractmethod
    def add_plugin(plugin_name : str, module_name : str, config : dict) -> str:
        pass

    @abstractmethod
    def add_algorithm(problem : str, file_path : str ) -> str:
        pass
