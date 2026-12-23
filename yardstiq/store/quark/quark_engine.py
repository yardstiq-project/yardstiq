import logging
from collections.abc import Collection
from enum import Enum
import tempfile
from typing import Any, override

from yardstiq.object import Algorithm, AlgorithmDef, ModuleDef, QuarkModule, QuarkAlgorithm
from ..qall.qall_engine import QallStore

from yardstiq.object.compatibility import Compatibility
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.object.engine_type import EngineType

from .create_source import create_module, create_algorithm

from qall.core.registry import WorkflowSpec
from qall.core import push_workflow_on_registry

from ..qall.utils import _collect_constraints

from .utils import create_algorithm_line

import yaml

class QuarkStore:
    name: str = "quark"
    version = "1.0"
    type = EngineType.QALL_HASH

    @staticmethod
    def add_quark_module(plugin_name: str, module_name: str, config: dict) -> list[QuarkModule]:
        process = create_module(plugin_name, module_name, config)

        flag = "preprocess"
        lst = []
        for content in process:
            with tempfile.NamedTemporaryFile(
                mode="w+", delete=True, suffix=".py", dir="."
            ) as file:
                file.write(content)
                file.flush()
                work = WorkflowSpec(file.name)
                _, dag = push_workflow_on_registry(
                    workflow_spec=work,
                    workflow_name=module_name,
                    local_only=True,
                    workflow_version="Quark:Pypi",
                )
                lst.append(
                    QuarkModule(
                        name= ":".join([plugin_name, module_name,flag]),
                        hash=dag.root_hash,
                        version= "1"
                    )
                )
                flag = "postprocess"

        if lst is None:
            raise ValueError("create_module returned an empty tuple.")
        return lst

    @staticmethod
    def create_module_quark(name : str, version : str) -> ModuleDef:
        return ModuleDef(
            name= name + "_" +version,
            function=None,
            version="1",
            tags=["quark", "plugin"],
        )

    @staticmethod
    def collect_constraints(hash : str) -> dict:
        constraints: dict[str, Any] = {}
        _collect_constraints(hash, constraints)
        return constraints

    @staticmethod
    def add_quark_algorithm_config(algorithm_name: str, config_path : str, config : dict) -> list[QuarkAlgorithm]:
        config : dict = yaml.safe_load(config_path)

        if config.get("plugins", None):
            plugins = config["plugins"]
            if isinstance(plugins, str):
                print(f"Warning: plugin {plugins} must me installed using 'ys module add <plugin name> -n <module name> -t quark'")
            elif isinstance(plugins, list):
                for plugin in plugins:
                    if not isinstance(plugin, str):
                        raise ValueError("Plugin must be a string")
                    print(f"Warning: plugin {plugin} must me installed using 'ys module add <plugin name> -n <module name> -t quark'")
            else :
                raise ValueError("Plugin(s) must be a string or a list of string")

        if config.get("pipelines", None):
            pipeline = config["pipelines"]
        elif config.get("pipeline", None): 
            pipeline = config["pipeline"]
        else:
            raise ValueError("Missing pipeline(s) definition")

        algorithms = create_algorithm_line(pipeline)
        lst = []
        for algorithm in algorithms:

            content, name = create_algorithm(algorithm, algorithm_name, config)
            with tempfile.NamedTemporaryFile(
                            mode="w+", delete=True, suffix=".py", dir="."
                        ) as file:
                            file.write(content)
                            file.flush()
                            work = WorkflowSpec(file.name)
                            _, dag = push_workflow_on_registry(
                                workflow_spec=work,
                                workflow_name=algorithm_name,
                                local_only=True,
                                workflow_version="Quark:Pypi",
                            )
                            lst.append(
                                QuarkAlgorithm(
                                    name= name,
                                    hash=dag.root_hash,
                                    version= "1"
                                )
                            )
        return lst

    

    @staticmethod
    def create_algorithm_quark(name : str, version : str) -> AlgorithmDef:
        pass
