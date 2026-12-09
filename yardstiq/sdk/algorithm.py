from functools import wraps
from typing import Any, Callable

from yardstiq.object import AlgorithmDef, Module


def algorithm(
    problem: str, version: str, **metadata: Any
) -> Callable[[Callable[..., list[Module]]], AlgorithmDef]:
    """Decorator to wrap a functiontion as a Yardstiq Algorithm.

    Args:
        problem: The problem category the algorithm solves.
        version: Non-empty version string for the algorithm.
        **metadata: Optional extra metadata attached to the Algorithm object.
    """
    if not isinstance(version, str) or not version.strip():
        raise TypeError("Algorithm must provide a non-empty version string.")

    def decorator_algorithm(function: Callable[..., list[Module]]) -> AlgorithmDef:
        @wraps(function)
        def wrapper(*args: Any, **call_kwargs: Any) -> list[Module]:
            result = function(*args, **call_kwargs)
            if (
                not result
                or not isinstance(result, list)
                or not all(isinstance(item, Module) for item in result)
            ):
                raise TypeError(
                    f"Algorithm '{function.__name__}' must return a list containing Module instances, "
                    f"but returned: {type(result).__name__}"
                )
            return result

        name = f"{problem}:{function.__name__}:{version}"
        version_ = f"{function.__name__}:{version}"
        return AlgorithmDef(
            name=name.lower(),
            problem=problem.lower(),
            version=version_.lower(),
            function=wrapper,
            kwargs=metadata,
        )

    return decorator_algorithm
