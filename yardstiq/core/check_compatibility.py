from yardstiq.object import Compatibility, Algorithm
from yardstiq.object.engine_type import EngineType
from yardstiq.store import StoreEngine
from typing import Any

from yardstiq.database import list_algorithms
from collections.abc import Collection
from enum import Enum


SUPPORTED_CONSTRAINTS: list = [
    "min_qubits",
    "min_shots",
    "min_ops",
    "qpu_modality",
    "qpu_topology",
    "qpu_technology",
    "qpu_gateset",
    "qpu_mcm_support",
    "qpu_reset_support"
]



def _normalize_val(val: Any) -> Any:
    if isinstance(val, Enum):
        return val.value
    if isinstance(val, (list, tuple, set, frozenset)):
        return [v.value if isinstance(v, Enum) else v for v in val]
    return val


def _meets_constraint(key: str, required: Any, available: Any) -> bool:
    """Evaluate whether a QPU spec satisfies an algorithm constraint."""
    if key.startswith("min"):
        return bool(available >= required)
    if key.startswith("max"):
        return bool(available <= required)
    if isinstance(required, Collection) and not isinstance(required, (str, bytes)):
        if isinstance(available, Collection) and not isinstance(
            available, (str, bytes)
        ):
            return set(required).issubset(set(available))
        return False
    return bool(available == required)


def _algorithm_compatibility(algorithm : Algorithm, qpu_constraints : dict, qpu_type: str)  -> Compatibility:
    is_compatible = True
    comparison: dict[str, tuple[str, str, str]] = {"Storage type" : (algorithm.storage, qpu_type, "[bold green]OK[/bold green]")}

    constraints = algorithm.constraints

    for key, limit in constraints.items():
        limit_val = _normalize_val(limit)

        if key not in SUPPORTED_CONSTRAINTS:
            comparison[key] = (str(limit_val), "N/A", "[yellow]SKIP[/yellow]")
            continue

        raw_spec = qpu_constraints.get(key)
        if raw_spec is None:
            comparison[key] = (str(limit_val), "None", "[yellow]SKIP[/yellow]")
            continue

        spec_val = _normalize_val(raw_spec)
        passed = _meets_constraint(key, limit_val, spec_val)

        if not passed:
            is_compatible = False
            comparison[key] = (
                str(limit_val),
                str(spec_val),
                "[bold red]FAIL[/bold red]",
            )
        else:
            comparison[key] = (
                str(limit_val),
                str(spec_val),
                "[bold green]OK[/bold green]",
                )

    return Compatibility(
        name=algorithm.name,
        hash=algorithm.hash,
        status=is_compatible,
        constraints=comparison,
        algorithm=algorithm,
    )


def compatibility_checker(problem : str, qpu_constraint : dict, qpu_type : EngineType ) -> list[Compatibility] :

    all_algorithms : dict[str, list[Algorithm]] = list_algorithms()
    algorithms = all_algorithms.get(problem)

    if not algorithms:
        raise LookupError(
            f"No registered algorithms found for problem '{problem}'. "
            "Did you run 'ys init'?"
        )

    return [
        _algorithm_compatibility(algorithm, qpu_constraint, qpu_type.value) if algorithm.storage == qpu_type.value else Compatibility(
            name=algorithm.name,
            hash=algorithm.hash,
            status=False,
            constraints={"Storage type" : (algorithm.storage, qpu_type.value, "[bold red]FAIL[/bold red]")},
            algorithm=algorithm,
        )
        for algorithm in algorithms
    ]
