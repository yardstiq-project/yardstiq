from dataclasses import dataclass, field
import inspect
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Algorithm:
    """Represents a registered Yardstiq algorithm."""

    name: str
    problem: str
    version: str
    func: Callable[..., Any]
    hash: Optional[str] = None
    id: Optional[str] = None
    kwargs: dict[str, Any] = field(default_factory=dict)

    @property
    def path(self) -> Optional[str]:
        return inspect.getsourcefile(self.func)

    def __call__(self, *args: Any, **call_kwargs: Any) -> Any:
        return self.func(*args, **call_kwargs)