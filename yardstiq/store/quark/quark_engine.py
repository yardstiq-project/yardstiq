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

from .create_source import create_module

from qall.core.registry import WorkflowSpec
from qall.core import push_workflow_on_registry

from ..qall.utils import _collect_constraints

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
    def add_quark_algorithm_config(folder: str, module: ModuleDef, requirement: list[str]) -> str:
        return


    @staticmethod
    def load_config(algorithm_name: str, config_path : str) -> list[QuarkAlgorithm]:
        pass


    @staticmethod
    def create_algorithm_quark(name : str, version : str) -> AlgorithmDef:
        pass
    
