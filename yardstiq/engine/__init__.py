import importlib
import pkgutil
from .qall_engine import QallEngine


def load_all_engines():
    """Automatically imports all modules in the current package to ensure that all engines are registered."""
    package_name = __name__
    package_path = __path__

    for _, module_name, _ in pkgutil.walk_packages(package_path):
        full_module_name = f"{package_name}.{module_name}"
        importlib.import_module(full_module_name)


load_all_engines()
