import logging
from collections.abc import Collection
from enum import Enum
from functools import lru_cache
from typing import Any

from qall.core import run as qall_run
from qall.core.daemon import push_artifact
from qall.core.workflow_run import WorkflowRunStatus
from qall.object.resource import ExecutionMode, Resource
from qall.provider.workflow.local.local_provider import LocalWorkflowProviderClient
from qall.registry import BlockRegistry

from yardstiq.core.resource import log_to_provider
from yardstiq.database.data_base import list_algorithms
from yardstiq.object import Algorithm, Engine
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun

logger = logging.getLogger(__name__)

SPEC_CONSTRAINTS: dict[str, str] = {
    "min_qubits": "available_qubits",
    "min_shots": "max_shots",
    "min_ops": "max_ops",
    "qpu_modality": "modality",
    "qpu_topology": "topology",
    "qpu_technology": "technology",
    "qpu_gateset": "gateset",
    "qpu_mcm_support": "mcm_support",
    "qpu_reset_support": "reset_support",
}


@lru_cache(maxsize=1)
def _get_block_registry() -> BlockRegistry:
    return BlockRegistry()


@lru_cache(maxsize=1)
def _get_local_provider() -> LocalWorkflowProviderClient:
    return LocalWorkflowProviderClient()


class Qall(Engine):
    name: str = "qall"

    @classmethod
    def find_resource(cls, workflow_info: WorkflowInfo) -> Resource:
        resources = cls._get_resources(workflow_info.local)
        return cls._check_availability(workflow_info.config.qpu, resources)

    @classmethod
    def run(
        cls,
        workflow_info: WorkflowInfo,
        algorithm: Algorithm,
        resource: Resource,
    ) -> WorkflowRun:
        if workflow_info.local:
            mode = ExecutionMode.local
        elif workflow_info.classic_local:
            mode = ExecutionMode.classical_local_quantum_remote
        else:
            mode = ExecutionMode.remote

        res = cls._run_algorithm_hash(algorithm, resource, workflow_info, mode)
        if not res.result or len(res.result) < 2:
            raise RuntimeError(
                f"Engine returned an empty or malformed result for '{algorithm.name}'."
            )

        wf_run, _ = res.result
        if wf_run.status != WorkflowRunStatus.DONE:
            raise RuntimeError(
                f"Workflow execution finished with status '{wf_run.status}' "
                f"(expected '{WorkflowRunStatus.DONE}')."
            )

        return res

    @classmethod
    def resource_summary(cls, resource: Resource) -> list[tuple[str, str]]:
        qpu = resource.qpu
        return [
            (
                "Name:",
                f"[bold]{resource.name}[/bold] ([dim]{resource.id}[/dim])",
            ),
            (
                "Provider / Region:",
                f"{resource.provider} ({resource.region}) — QPU backend: {qpu.provider}",
            ),
            (
                "Type / Modality:",
                f"{cls._normalize_val(qpu.type)} / {cls._normalize_val(qpu.modality)}",
            ),
            (
                "Capacity:",
                f"{qpu.available_qubits} qubits | {qpu.max_shots:,} max shots | {qpu.max_ops:,} max ops",
            ),
            (
                "Availability:",
                f"[green]{cls._normalize_val(resource.availability)}[/green] "
                f"({resource.price.price_per_hour:.2f} {resource.price.currency}/h)",
            ),
        ]

    @staticmethod
    def _check_availability(qpu: str, resources: list[Resource]) -> Resource:
        matching = [res for res in resources if res.name == qpu]

        if not matching:
            raise LookupError(f"Hardware '{qpu}' not found in provider resources.")
        if len(matching) > 1:
            raise ValueError(
                f"Multiple resources ({len(matching)}) found for '{qpu}'. Please adjust filters."
            )
        return matching[0]

    @staticmethod
    def _get_resources(local: bool) -> list[Resource]:
        if local:
            return _get_local_provider().list_quantum_resources()

        provider = log_to_provider()
        if not provider:
            raise ConnectionError("Provider client is required for remote execution.")
        return provider.list_quantum_resources()

    @staticmethod
    def _run_algorithm_hash(
        algorithm: Algorithm,
        resource: Resource,
        workflow: WorkflowInfo,
        mode: ExecutionMode,
    ) -> WorkflowRun:
        if not algorithm.hash:
            raise ValueError(f"Algorithm '{algorithm.name}' has no registered hash.")

        artifact_hash: str | None = None
        try:
            artifact_hash = push_artifact(
                {"args": (workflow.instance.dataset,), "kwargs": {}}
            )
        except Exception as exc:
            logger.warning(
                "Failed to push dataset '%s' as an artifact: %s",
                workflow.instance.dataset,
                exc,
            )

        res = qall_run(
            entrypoint_hash=algorithm.hash,
            allowed_qpus=[resource.name],
            execution_mode=mode,
            run_input_artifact_hash=artifact_hash,
        )
        return WorkflowRun(workflow, version=algorithm.version, result=res)

    @staticmethod
    def _normalize_val(val: Any) -> Any:
        if isinstance(val, Enum):
            return val.value
        if isinstance(val, (list, tuple, set, frozenset)):
            return [v.value if isinstance(v, Enum) else v for v in val]
        return val

    @classmethod
    def compatibility_check(
        cls, problem: str, resource: Resource
    ) -> list[Compatibility]:
        all_algorithms = list_algorithms()
        algorithms = all_algorithms.get(problem)
        if not algorithms:
            raise LookupError(
                f"No registered algorithms found for problem '{problem}'. "
                "Did you run 'ys init'?"
            )

        return [
            cls._check_algorithm_compatibility(algorithm, resource)
            for algorithm in algorithms
        ]

    @staticmethod
    def select_algorithm(compatibilities: list[Compatibility]) -> Algorithm | None:
        for element in compatibilities:
            if element.status:
                return element.algorithm
        return None

    @staticmethod
    def _meets_constraint(key: str, required: Any, available: Any) -> bool:
        """Evaluate whether a QPU spec satisfies an algorithm constraint."""
        if key.startswith("min"):
            return bool(available >= required)
        if key.startswith("max"):
            return bool(available <= required)
        if isinstance(required, Collection) and not isinstance(required, (str, bytes)):
            if isinstance(available, Collection) and not isinstance(available, (str, bytes)):
                return set(required).issubset(set(available))
            return False
        return bool(available == required)

    @classmethod
    def _check_algorithm_compatibility(
        cls, algorithm: Algorithm, resource: Resource
    ) -> Compatibility:
        """Evaluate all quantum hardware constraints of an algorithm against a QPU resource."""
        if algorithm.hash is None:
            raise ValueError(
                f"Algorithm '{algorithm.name}' is missing a Qall registry hash."
            )

        constraints: dict[str, Any] = {}
        collect_constraints(algorithm.hash, constraints)

        is_compatible = True
        comparison: dict[str, tuple[str, str, str]] = {}

        for key, limit in constraints.items():
            limit_val = cls._normalize_val(limit)

            qpu_attr = SPEC_CONSTRAINTS.get(key)
            if not qpu_attr:
                comparison[key] = (str(limit_val), "N/A", "[yellow]SKIP[/yellow]")
                continue

            raw_spec = getattr(resource.qpu, qpu_attr, None)
            if raw_spec is None:
                comparison[key] = (str(limit_val), "None", "[yellow]SKIP[/yellow]")
                continue

            spec_val = cls._normalize_val(raw_spec)
            passed = cls._meets_constraint(key, limit_val, spec_val)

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

    @staticmethod
    def login() -> None:
        raise NotImplementedError("Qall.login() is not implemented yet.")

    @staticmethod
    def logout() -> None:
        raise NotImplementedError("Qall.logout() is not implemented yet.")

    @staticmethod
    def add() -> None:
        raise NotImplementedError("Qall.add() is not implemented yet.")

    @staticmethod
    def delete() -> None:
        raise NotImplementedError("Qall.delete() is not implemented yet.")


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
            # Merge collection constraints (e.g. union of required gatesets across sub-tasks)
            merged = list(dict.fromkeys([*constraints[key], *val]))
            constraints[key] = merged

    for child_hash in task.children.values():
        collect_constraints(child_hash, constraints, visited)