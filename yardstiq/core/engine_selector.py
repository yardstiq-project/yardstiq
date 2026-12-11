from yardstiq.engine import Engine
from yardstiq.engine import Qall

DEFAULT = Qall


def select_engine() -> Engine | None:
    """Selects the yardstiq engine"""

    return DEFAULT
