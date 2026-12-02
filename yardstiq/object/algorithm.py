from typing import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Algorithm:
    """"""

    name: str
    problem: str
    version: str
    func: Callable
    hash: str = None
    id: str = "Not registered"
    qall_args: dict = field(default_factory=dict)

    def __call__(self, *args, **kwargs):
        return self.func(*args, **kwargs)
