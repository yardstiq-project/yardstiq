from yardstiq.object.engine_type import EngineType
from yardstiq.object import AlgorithmDef, ModuleDef

from .create_source import create_module

class QuarkStore:
    name: str = "quark"
    version = "1.0"
    type = EngineType.QALL_HASH

    @staticmethod
    def add_module(plugin_name : str, module_name : str, config : dict) -> str:
        
        
        return create_module(plugin_name, module_name, config)
        pass

    @staticmethod
    def add_algorithm(problem : str, file_path : str ) -> str:
        pass


