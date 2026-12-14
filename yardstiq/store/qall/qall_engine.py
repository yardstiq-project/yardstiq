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
from .utils import collect_constraints, _get_local_provider



class QallStore(StoreEngine):
    name: str = "qall"

    

