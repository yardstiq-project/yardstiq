from __future__ import annotations
from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from yardstiq.object import Module


class ModuleRegistry:
    """ModuleRegistry is a registry that holds all the modules registered in the system."""

    _modules: dict[str, list[Module]] = {}

    def register_module(cls, module: Module):
        """Register a module in the ModuleRegistry."""
        lst = cls._modules.setdefault(module.name, [])
        existing_versions = {mod.version for mod in lst}

        base_version = module.version
        new_version = base_version
        counter = 1

        while new_version in existing_versions:
            new_version = f"{base_version}.{counter}"
            counter += 1

        if new_version != module.version:
            module = replace(module, version=new_version)

        lst.append(module)

    def get_module(cls, name: str, version: str | None = None) -> Module:
        """Get a module from the ModuleRegistry matching the name and optional version."""
        if name not in cls._modules or not cls._modules[name]:
            raise KeyError(f"Module with name '{name}' is not registered.")

        modules = cls._modules[name]

        if version is None:
            return modules[-1]

        for module in modules:
            if module.version == version:
                return module

        raise KeyError(
            f"Module '{name}' with version '{version}' is not registered."
        )

    def get_modules(cls) -> dict[str, list[Module]]:
        """Get all registered modules."""
        return cls._modules

    def __getitem__(cls, name: str) -> list[Module]:
        """Get a module from the ModuleRegistry"""
        return cls.get_module(name)

    def get_modules_file(cls, path: str) -> list[Module]:
        return [
            module
            for modules in cls._modules.values()
            for module in modules
            if module.path == path
        ]

    def get_non_local(cls) -> list[Module]:
        return [
            module
            for modules in cls._modules.values()
            for module in modules
            if module.local is False
        ]

    def clear(cls):
        cls._modules = {}


module_database: ModuleRegistry = ModuleRegistry()


def register_module(module: Module) -> bool:
    module_database.register_module(module)
    return True