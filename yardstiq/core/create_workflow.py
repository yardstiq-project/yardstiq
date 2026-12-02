from yardstiq.object.config import Config
from yardstiq.object.instance import Instance
from yardstiq.object.workflow import WorkflowInfo


def create_workflow_info(
    instance: Instance,
    config: Config,
    local: bool = False,
    classic_local: bool = False,
    debug: bool = False,
) -> WorkflowInfo:
    """Function that checks availability of the dataset and"""

    return WorkflowInfo(instance, config, local, classic_local)
