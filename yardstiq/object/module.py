from dataclasses import dataclass, field
import inspect
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Module:
    """Wrapper for a callable step dispatched on a specific resource (CPU, GPU, or QPU)."""

    name: str
    func: Callable[..., Any]
    version: str
    tags: list[str] = field(default_factory=list)
    id: Optional[str] = None
    hash: Optional[str] = None
    kwargs: dict[str, Any] = field(default_factory=dict)

    @property
    def function(self) -> Callable[..., Any]:
        """Backwards-compatible alias for `func`."""
        return self.func

    @property
    def path(self) -> Optional[str]:
        return inspect.getsourcefile(self.func)

    def __call__(self, *args: Any, **call_kwargs: Any) -> Any:
        return self.func(*args, **call_kwargs)