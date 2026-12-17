import logging
from collections.abc import Collection
from enum import Enum
from typing import Any

from qall.core import run as qall_run
from qall.core.daemon import push_artifact
from qall.core.workflow_run import WorkflowRunStatus
from qall.object.resource import ExecutionMode, Resource
from qall.core.provider import login_provider, logout_provider

from yardstiq.object import Algorithm
from yardstiq.runner.runner_engine import RunnerEngine
from yardstiq.object.compatibility import Compatibility
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.core.check_compatibility import SUPPORTED_CONSTRAINTS
from yardstiq.object.engine_type import EngineType
from yardstiq.object.resource_info import ResourceInfo, ResourceMeta, PricingInfo, ResourceSpecs

from .resource import log_to_provider, LOCAL_RESOURCES

from .utils import _get_local_provider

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


class QallRunner(RunnerEngine):

    name: str = "qall"
    version = "1.0"
    type = EngineType.QALL_HASH


    @staticmethod
    def list_provider_resources(local: bool = False) -> None | list[Resource]:
        """Returns all resources available from provider"""

        if not local:
            provider = log_to_provider()
            if provider is None:
                return None
            lst = provider.list_quantum_resources()
        else:
            lst = LOCAL_RESOURCES.list_quantum_resources()

        return lst


    @classmethod
    def _constraint_dict(cls, resource : Resource) -> dict:
        dct = {}

        for elem in SUPPORTED_CONSTRAINTS:
            qall_spec = SPEC_CONSTRAINTS.get(elem)
            if qall_spec is None:
                dct[elem] = None
                continue
            
            val = getattr(resource.qpu, qall_spec, None)
            if val is None:
                dct[elem] = None
            else:
                dct[elem] = cls._normalize_val(val)
        return dct
                    

    @classmethod
    def find_resource(cls, workflow_info: WorkflowInfo) -> tuple[Resource, dict]:
        resources = cls._get_resources(workflow_info.local)
        resource = cls._check_availability(workflow_info.config.qpu, resources)
        constraints = cls._constraint_dict(resource)
        return resource, constraints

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
    def _normalize_val(val: Any) -> Any:
        if isinstance(val, Enum):
            return val.value
        if isinstance(val, (list, tuple, set, frozenset)):
            return [v.value if isinstance(v, Enum) else v for v in val]
        return val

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
    def select_algorithm(compatibilities: list[Compatibility]) -> Algorithm | None:
        for element in compatibilities:
            if element.status:
                return element.algorithm
        return None

    @staticmethod
    def login(provider_name: str, creds: dict[str, Any]) -> bool:
        """Login to provider using Qall"""
        return login_provider(provider_name, creds)

    @staticmethod
    def logout() -> str:
        return logout_provider()

    @staticmethod
    def resource_info(resource: Resource) -> ResourceInfo:
        """Constructs a ResourceInfo object from a Resource object"""

        pricing_content = {}
        if resource.price:
            if resource.price.price_per_hour > 0:
                pricing_content["price_per_hour"] = resource.price.price_per_hour
            if resource.price.price_per_shot > 0:
                pricing_content["price_per_shot"] = resource.price.price_per_shot
            if resource.price.price_per_circuit > 0:
                pricing_content["price_per_circuit"] = resource.price.price_per_circuit
        if pricing_content:
            pricing_info = PricingInfo(currency=resource.price.currency, content=pricing_content)
        else:
            pricing_info = PricingInfo(currency=resource.price.currency, content={})

        return ResourceInfo(
            info = ResourceMeta(
                name=resource.name,
                id=resource.id,
                provider=resource.provider,
                availability=resource.availability.value,
                description=resource.description,
                region=resource.region
            ),
            pricing = pricing_info,
            qpu_specs = ResourceSpecs(
                model_name=resource.qpu.model_name,
                type=resource.qpu.type.value,
                qubits_count=resource.qpu.available_qubits,
                modality=resource.qpu.modality.value,
                technology=resource.qpu.technology.value,
                topology=resource.qpu.topology.value,
                shot_limit=resource.qpu.max_shots,
                ops_limit=resource.qpu.max_ops,
                mcm=resource.qpu.mcm_support,
                reset=resource.qpu.reset_support,
                bookable=resource.qpu.bookable,
                gateset=resource.qpu.gateset if resource.qpu.gateset else []
            )
        )

    @classmethod
    def list_resource_info(cls, lst: list[Resource]) -> list[ResourceInfo]:
        """Constructs a list of ResourceInfo objects from a list of Resource objects"""
        return [cls.resource_info(resource) for resource in lst]
