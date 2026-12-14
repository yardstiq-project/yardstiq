from typing import Any
from functools import lru_cache
from qall.registry import BlockRegistry
from qall.provider.workflow.local.local_provider import LocalWorkflowProviderClient


@lru_cache(maxsize=1)
def _get_block_registry() -> BlockRegistry:
    return BlockRegistry()


@lru_cache(maxsize=1)
def _get_local_provider() -> LocalWorkflowProviderClient:
    return LocalWorkflowProviderClient()


def collect_constraints(
    node_hash: str,
    constraints: dict[str, Any],
    visited: set[str] | None = None,
) -> None:
    """Recursively aggregate quantum hardware constraints across a workflow DAG."""
    if visited is None:
        visited = set()
    if node_hash in visited:
        return
    visited.add(node_hash)

    registry = _get_block_registry()
    task = registry.get_node_from_local(node_hash)

    for key, val in task.resources.quantum.to_dict().items():
        if val is None or val is False:
            continue

        if key not in constraints:
            constraints[key] = val
        elif key.startswith("max"):
            constraints[key] = min(constraints[key], val)
        elif key.startswith("min"):
            constraints[key] = max(constraints[key], val)
        elif isinstance(val, (list, set, tuple)) and isinstance(
            constraints[key], (list, set, tuple)
        ):
            merged = list(dict.fromkeys([*constraints[key], *val]))
            constraints[key] = merged

    for child_hash in task.children.values():
        collect_constraints(child_hash, constraints, visited)
