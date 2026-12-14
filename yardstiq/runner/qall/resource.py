from qall.object.resource import Resource
from qall.provider.workflow import get_provider_client_by_name
from qall.provider.workflow.provider_client import WorkflowProviderClient
from qall.provider.login import get_provider_login_credentials, get_logged_provider_name
from qall.provider.workflow.local.local_provider import LocalWorkflowProviderClient

LOCAL_RESOURCES = LocalWorkflowProviderClient()


def log_to_provider() -> WorkflowProviderClient | None:
    """Log to provider using stored data"""
    name = get_logged_provider_name()
    creds = get_provider_login_credentials()

    if creds is None or name is None:
        return None

    provider = get_provider_client_by_name(name)
    provider.login(creds.credentials)
    return provider
