from yardstiq.object import Compatibility
from yardstiq.runner import RunnerEngine
from yardstiq.store import StoreEngine
from typing import Any


def compatibility_checker(store : StoreEngine, constraint : dict, problem : str) -> list[Compatibility] :

    all_algorithms : dict[str, list] = store.list_algorithms()
    algorithms = all_algorithms.get(problem)

    if not algorithms:
        raise LookupError(
            f"No registered algorithms found for problem '{problem}'. "
            "Did you run 'ys init'?"
        )

    return [
        store.check_algorithm_compatibility(algorithm, constraint)
        for algorithm in algorithms
    ]
