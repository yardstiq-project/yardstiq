from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.engine import QallEngine


def create_workflowrun(
    workflow_info: WorkflowInfo, engine: str, debug: bool = False
) -> WorkflowRun | None:
    """Function that take a workflow and uses a engine to run it."""

    return QallEngine.run_workflowinfo(workflow_info, debug)
