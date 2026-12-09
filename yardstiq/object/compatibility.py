from enum import Enum
from dataclasses import dataclass
from .algorithm import Algorithm


@dataclass(frozen=True)
class Compatibility:
    name : str
    hash : str
    status : bool
    constraints : dict[str, tuple]
    algorithm : Algorithm