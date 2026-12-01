import importlib
import pkgutil
import json

from yardstiq.database.data_base import cursor
from yardstiq.object.module import Module
from yardstiq.registry import module_database
from yardstiq.database.data_base import get_modules

def load_all_algorithms():
    """Automatically imports all modules in the current package to ensure that all modules are registered."""
    package_name = __name__
    package_path = __path__

    for _, module_name, _ in pkgutil.walk_packages(package_path):
        full_module_name = f"{package_name}.{module_name}"
        importlib.import_module(full_module_name)


def placeholder_qall(data):
    """qall func to run task using hash"""
    return data


def load_db():
    """Loads all modules stored in database"""
    data = get_modules()
    if not data:
        return
    
    for row in data:
        module_id, name, version, module_hash, tags_str = row

        try:
            tags = json.loads(tags_str) if tags_str else []
        except json.JSONDecodeError:
            tags = []

        module = Module(
            name=name,
            function=placeholder_qall,
            version=version,
            local=True,
            tags=tags,
            qall_args={},
            hash=module_hash,
            id=module_id
        )

        module_database.register_module(module)


load_all_algorithms()
load_db()
