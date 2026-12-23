from yardstiq.store import StoreEngine, QallStore, QuarkStore
from yardstiq.runner import RunnerEngine, QallRunner


DEFAULT_STORE = QallStore
DEFAULT_RUNNER = QallRunner

def select_store_engine(name: str = None) -> StoreEngine | QuarkStore | None:
    """Selects the yardstiq store engine"""

    if name == "quark":
        return QuarkStore

    return DEFAULT_STORE

def select_runner_engine() -> RunnerEngine | None :
    """Selects the yarstiq runner engine"""

    return DEFAULT_RUNNER
