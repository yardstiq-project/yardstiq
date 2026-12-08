import inspect
from typing import Callable

from yardstiq.object.module import Module


def module(
    name: str = None,
    tags: list[str] = None,
    version: str = "latest",
    **kwargs,
):
    """module decorator to register a module in the ModuleRegistry.

    Args:
        name (str): The name of the module.
        tags (list[str], optional): A list of tags associated with the module. Defaults to None.
    """
    tags = tags or []

    def decorator_module(func: Callable):
        module_name = name if name else func.__name__
        module = Module(
            name=module_name,
            function=func,
            version=version,
            tags=tags,
            id=None,
            hash=None,
            kwargs=kwargs,
        )

        return module

    return decorator_module
