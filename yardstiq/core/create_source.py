import ast
import inspect
import textwrap
from typing import Any
from yardstiq.object.module import Module


def _format_kwargs(kwargs: dict[str, Any] | None) -> str:
    """Formate un dictionnaire d'arguments en chaîne de paramètres Python."""
    if not kwargs:
        return ""
    return ", ".join(f"{cle}={repr(valeur)}" for cle, valeur in kwargs.items())


def _is_module_registered(module: Module) -> bool:
    """Vérifie de manière uniforme si un module possède un hash enregistré valide."""
    return bool(module.hash and module.hash != "Not registered")


def remove_module_decorator(source: str) -> str:
    """Retire le décorateur @module (ou @pkg.module) du code source d'une fonction."""
    dedented = textwrap.dedent(source)
    tree = ast.parse(dedented)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            new_decorators = []
            for dec in node.decorator_list:
                is_bare = (isinstance(dec, ast.Name) and dec.id == "module") or (
                    isinstance(dec, ast.Attribute) and dec.attr == "module"
                )
                is_call = isinstance(dec, ast.Call) and (
                    (isinstance(dec.func, ast.Name) and dec.func.id == "module")
                    or (
                        isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "module"
                    )
                )

                if not (is_bare or is_call):
                    new_decorators.append(dec)

            node.decorator_list = new_decorators
            break

    return ast.unparse(tree)


def create_task(modules: list[Module], entrypoint: bool = False) -> str:
    func_defs = []
    for module in modules:
        raw_source = inspect.getsource(module.function)
        source = remove_module_decorator(raw_source)

        module_kwargs = getattr(module, "kwargs", {}) or {}
        if entrypoint:
            module_kwargs = {"entrypoint": True, **module_kwargs}

        qall_args = _format_kwargs(module_kwargs)
        func_defs.append(f"@qall.task({qall_args})\n{source}")

    return "\n\n".join(func_defs) + "\n\n"


def create_workflow(
    modules: list[Module],
    args: dict[str, Any] | None = None,
) -> str:
    qall_args = _format_kwargs(args)

    core_lines = [
        f"@workflow({qall_args})",
        "def dynamique_source(config=None):",
        "    res = None",
    ]

    for module in modules:
        if _is_module_registered(module):
            core_lines.append(f"    res = qall.run('{module.hash}', res)")
        else:
            core_lines.append(f"    res = {module.name}(res)")

    return "\n".join(core_lines) + "\n"


def create_source(
    modules: list[Module],
    args: dict[str, Any] | None = None,
) -> str:
    func_defs = []
    qall_args = _format_kwargs(args)

    core_lines = [
        f"@qall.workflow({qall_args})",
        "def source(config):",
        "    res = config",
    ]

    for module in modules:
        if _is_module_registered(module):
            core_lines.append(f"    res = qall.run('{module.hash}', res)")
        else:
            raw_source = inspect.getsource(module.function)
            source = remove_module_decorator(raw_source)

            # NOTE : Vérifie si ton objet Module utilise `kwargs` ou `qall_args`
            module_kwargs = (
                getattr(module, "qall_args", None)
                or getattr(module, "kwargs", {})
                or {}
            )
            task_args = _format_kwargs(module_kwargs)
            func_defs.append(f"@qall.task({task_args})\n{source}")

            core_lines.append(f"    res = {module.name}(res)")

    core_lines.append("    return (res, config)")

    tasks_block = "\n\n".join(func_defs)
    workflow_block = "\n".join(core_lines)

    if tasks_block:
        return f"{tasks_block}\n\n\n{workflow_block}\n"
    return f"{workflow_block}\n"
