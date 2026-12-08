from enum import Enum
from dataclasses import dataclass


@dataclass(frozen=True)
class CompatibilityStatus(Enum):
    VALID = 0
    INVALID = 1

@dataclass(frozen=True)
class Compatibility:
    name : str
    hash : str
    status : CompatibilityStatus
    constraints : dict