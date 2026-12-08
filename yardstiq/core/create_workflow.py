from yardstiq.object.config import Config
from yardstiq.object.instance import Instance
from yardstiq.object.workflow import WorkflowInfo


def create_workflow_info(
    instance: Instance,
    config: Config,
    local: bool = False,
    classic_local: bool = False,
) -> WorkflowInfo:
    """Creates the structure needed to run the instance"""
  
    return WorkflowInfo(instance, config, local, classic_local)
