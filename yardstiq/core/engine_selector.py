from yardstiq.object.workflow import Engine
from yardstiq.object import Engine
from yardstiq.engine import QallEngine

DEFAULT = QallEngine

def select_engine() -> Engine | None:
    """Selects the yardstiq engine"""

    return DEFAULT
