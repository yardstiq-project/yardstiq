from yardstiq.store import Engine
from yardstiq.store import Qall

DEFAULT = Qall


def select_engine() -> Engine | None:
    """Selects the yardstiq engine"""

    return DEFAULT
