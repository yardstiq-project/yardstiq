from collections import defaultdict
import json
from yardstiq.object import Algorithm, Module
from typing import Callable


def create_module_dict(data: list) -> dict[str, list[Module]]:
    grouped: dict[str, list[Module]] = defaultdict(list)
    for row in data:
        mod = _module(row)
        grouped[mod.name].append(mod)
    return dict(grouped)


def create_algorithm_dict(data: list) -> dict[str, list[Algorithm]]:
    grouped: dict[str, list[Algorithm]] = defaultdict(list)
    for row in data:
        algo = _algorithm(row)
        grouped[algo.problem].append(algo)
    return dict(grouped)


def _module(data: tuple) -> Module:
    return Module(
        id=data[0],
        name=data[1],
        version=data[2],
        hash=data[3],
        tags=json.loads(data[4]) if data[4] else [],
        constraints=json.loads(data[5]) if data[5] else {},
        storage= data[6]
    )

def _algorithm(data: tuple) -> Algorithm:
    return Algorithm(
        name=f"{data[1]}:{data[2]}",
        id=data[0],
        problem=data[1],
        version=data[2],
        hash=data[3],
        constraints=json.loads(data[4]) if data[4] else {},
        storage= data[5]
    )


def determine_version(name: str, version: str, getter: Callable) -> str:
    """Compute the next incremental patch suffix '<version>.<N>' for a module."""
    base_version = version.strip()
    if not base_version:
        raise ValueError("Base version cannot be empty.")

    lst = getter(name) or []
    prefix = f"{base_version}."
    max_index = -1

    for elem in lst:
        if elem.version.startswith(prefix):
            suffix = elem.version[len(prefix) :]
            if suffix.isdigit():
                max_index = max(max_index, int(suffix))

    return f"{base_version}.{max_index + 1}"
