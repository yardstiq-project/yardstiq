from functools import lru_cache
from qall.registry import BlockRegistry
from qall.provider.workflow.local.local_provider import LocalWorkflowProviderClient



@lru_cache(maxsize=1)
def _get_local_provider() -> LocalWorkflowProviderClient:
    return LocalWorkflowProviderClient()