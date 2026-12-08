from collections import defaultdict
import json
from yardstiq.object import Algorithm, Module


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
        name=data[1],
        function=None,
        version=data[2],
        tags=json.loads(data[4]) if data[4] else [],
        id=data[0],
        hash=data[3],
    )


def _algorithm(data: tuple) -> Algorithm:
    return Algorithm(
        name=f"{data[1]}:{data[2]}",
        problem=data[1],
        version=data[2],
        function=None,
        id=data[0],
        hash=data[3],
    )
