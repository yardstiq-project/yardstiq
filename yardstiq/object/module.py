from dataclasses import dataclass, field
import inspect
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Module:
    """Wrapper for a callable step dispatched on a specific resource (CPU, GPU, or QPU)."""

    name: str
    version: str
    id: Optional[str]
    hash: Optional[str]
    constraints : dict
    storage : str
    tags: list[str] = field(default_factory=list)



@dataclass(frozen=True)
class ModuleDef:
    """Wrapper for a callable step dispatched on a specific resource (CPU, GPU, or QPU)."""

    name: str
    function: Callable[..., Any]
    version: str
    tags: list[str] = field(default_factory=list)
    kwargs: dict[str, Any] = field(default_factory=dict)

    @property
    def path(self) -> Optional[str]:
        unwrapped = inspect.unwrap(self.function)
        return inspect.getsourcefile(unwrapped) or unwrapped.__code__.co_filename

    def __call__(self, *args: Any, **call_kwargs: Any) -> Any:
        return self.function(*args, **call_kwargs)

@dataclass(frozen=True)
class QuarkModule:
    name : str
    hash : str
    version : str
