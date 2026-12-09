import inspect
from typing import Callable

from yardstiq.object.module import ModuleDef


def module(
    name: str = None,
    tags: list[str] = None,
    version: str = None,
    **kwargs,
):
    """module decorator to register a module in the ModuleRegistry.

    Args:
        name (str): The name of the module.
        tags (list[str], optional): A list of tags associated with the module. Defaults to None.
    """

    if callable(name):
        raise TypeError(
            "Decorator @module must be called with arguments, e.g. @module(version='1.0')."
        )

    if name is not None and (not isinstance(name, str) or not name.strip()):
        raise TypeError("Module 'name' must be a non-empty string when provided.")

    tags = tags or []
    lst = []
    for tag in tags:
        lst.append(tag.lower())

    if not isinstance(version, str) or not version.strip():
        raise TypeError("Module must provide a non-empty version string.")

    def decorator_module(func: Callable):
        module_name = name if name else func.__name__
        module = ModuleDef(
            name=module_name.lower(),
            function=func,
            version=version.lower(),
            tags=lst,
            kwargs=kwargs,
        )

        return module

    return decorator_module
