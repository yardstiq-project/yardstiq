from enum import Enum
import tempfile
import textwrap
import traceback

from qall.core import create_workflow_run, run_task, run
from qall.object.resource import QpuSpec, Resource, ExecutionMode
from qall.provider.workflow.local.local_provider import LocalWorkflowProviderClient
from qall.registry import BlockRegistry
from qall.core.artifact import deserialize_local_artifact
from qall.core.daemon import push_artifact
from qall.core.workflow_run import WorkflowRunStatus
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from yardstiq.core.create_source import create_source
from yardstiq.core.resources import WorkflowProviderClient, log_to_provider
from yardstiq.object import Algorithm, Engine
from yardstiq.object.workflow import WorkflowInfo, WorkflowRun
from yardstiq.registry import algorithm_database

DISK = BlockRegistry()
LOCAL_RESOURCES = LocalWorkflowProviderClient()
CONSOLE = Console()

SPEC_CONSTRAINTS = {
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


def debug_print(msg: str, debug: bool, style: str = "dim cyan") -> None:
    """Print a styled debug message when debug mode is enabled."""
    if debug:
        CONSOLE.print(f"[{style}][DEBUG][/{style}] {msg}")


class Qall(Engine):
    name: str = "qall"

    @classmethod
    def run_workflowinfo(
        cls, workflow: WorkflowInfo, debug: bool = False
    ) -> WorkflowRun | None:
        provider = log_to_provider()

        if workflow.local:
            mode = ExecutionMode.local
        elif workflow.classic_local:
            mode = ExecutionMode.classical_local_quantum_remote
        else:
            mode = ExecutionMode.remote

        debug_print(f"Execution mode: [bold]{mode.value}[/bold]", debug)

        try:
            resources = cls._get_resources(workflow.local, provider)
            resource = cls._check_availability(workflow.config.hardware, resources)
            if debug:
                cls._log_resource_summary(resource)

            algorithm = cls._get_algorithm(
                workflow.instance.problem, resource.qpu, debug
            )
            debug_print(
                f"Algorithm selected: [bold green]{algorithm.name}[/bold green] (hash: [dim]{algorithm.hash or 'None'}[/dim])",
                debug,
            )
        except Exception as e:
            CONSOLE.print(
                f"[bold red]Failed to prepare workflow execution:[/bold red] {e}"
            )
            return None

        try:
            if not algorithm.hash :
                debug_print(
                    "Algorithm not in qall registry -> generating temp file from source",
                    debug,
                )
                res =  cls._run_algorithm_source(algorithm, resource, workflow, mode)
            else :
                debug_print("Algorithm found in qall registry -> running via hash", debug)
                res =  cls._run_algorithm_hash(algorithm, resource, workflow, mode)
        except Exception as e:
            CONSOLE.print(
                f"[bold red]Failed to execute algorithm {algorithm.version}. Reason:[/bold red] {e}"
            )
            if debug:
                CONSOLE.print(traceback.format_exc())
            return None

        wf_run, artifacts = res.result

        if wf_run.status != WorkflowRunStatus.DONE:
            print(f"Error : Workflow failed")

        return res


    @classmethod
    def _log_resource_summary(cls, resource: Resource) -> None:
        qpu = resource.qpu
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="bold cyan", justify="right")
        grid.add_column()

        grid.add_row(
            "Name:", f"[bold]{resource.name}[/bold] ([dim]{resource.id}[/dim])"
        )
        grid.add_row(
            "Provider / Region:",
            f"{resource.provider} ({resource.region}) — QPU backend: {qpu.provider}",
        )
        grid.add_row(
            "Type / Modality:",
            f"{cls._normalize_val(qpu.type)} / {cls._normalize_val(qpu.modality)}",
        )
        grid.add_row(
            "Capacity:",
            f"{qpu.available_qubits} qubits | {qpu.max_shots:,} max shots | {qpu.max_ops:,} max ops",
        )
        grid.add_row(
            "Availability:",
            f"[green]{cls._normalize_val(resource.availability)}[/green] ({resource.price.price_per_hour:.2f} {resource.price.currency}/h)",
        )

        CONSOLE.print(
            Panel(
                grid,
                title="[bold]Selected Resource[/bold]",
                border_style="cyan",
                expand=False,
            )
        )

    @classmethod
    def _get_algorithm(
        cls, problem: str, filters: QpuSpec, debug: bool = False
    ) -> Algorithm:
        algorithms = algorithm_database[problem]
        debug_print(
            f"Evaluating [bold]{len(algorithms)}[/bold] candidate algorithm(s) for problem '[bold]{problem}[/bold]'",
            debug,
        )

        compatible_algos = [
            algo
            for algo in algorithms
            if cls._check_algo_compatibility(algo, filters, debug)
        ]

        if not compatible_algos:
            raise LookupError(
                f"No algorithms found to run '{problem}' on '{filters.model_name}'"
            )

        return compatible_algos[0]

    @staticmethod
    def _check_availability(qpu: str, resources: list[Resource]) -> Resource:
        matching = [res for res in resources if res.name == qpu]

        if not matching:
            raise LookupError(f"Hardware '{qpu}' not found in provider resources")
        if len(matching) > 1:
            raise ValueError(
                f"Multiple resources found for '{qpu}'. Please adjust filters."
            )
        return matching[0]

    @staticmethod
    def _get_resources(
        local: bool, provider: WorkflowProviderClient | None
    ) -> list[Resource]:
        if local:
            return LOCAL_RESOURCES.list_quantum_resources()
        if not provider:
            raise ConnectionError("Provider client is required for remote execution")
        return provider.list_quantum_resources()

    @staticmethod
    def _run_algorithm_hash(
        algorithm: Algorithm,
        resource: Resource,
        workflow: WorkflowInfo,
        mode: ExecutionMode,
    ) -> WorkflowRun:
        artifact_hash = None
        try :
            artifact_hash = push_artifact({"args" : (workflow.instance.dataset,), "kwargs" : {}})
        except Exception as e:
            print(f"Warning: Tried create {workflow.instance.dataset} as an artifact. Fail reason : {e}")
        
        res = run(
            entrypoint_hash=algorithm.hash,
            allowed_qpus=[resource.name],
            execution_mode=mode,
            run_input_artifact_hash=artifact_hash
        )
        return WorkflowRun(workflow, version=algorithm.version, result=res)

    @staticmethod
    def _run_algorithm_source(
        algorithm: Algorithm,
        resource: Resource,
        workflow: WorkflowInfo,
        mode: ExecutionMode,
    ) -> WorkflowRun:
        artifact_hash = None
        try :
            artifact_hash = push_artifact({"args" : (workflow.instance.dataset,), "kwargs" : {}})
        except Exception as e:
            print(f"Warning: Tried create {workflow.instance.dataset} as an artifact. Fail reason : {e}")
        algo_source = create_source(algorithm.func(workflow.config), algorithm.qall_args)

        header = textwrap.dedent("""\
            import qall
            import qiskit

        """)
        with tempfile.NamedTemporaryFile(mode="w+", suffix=".py") as file:
            file.write(header + algo_source)
            file.flush()

            res = run(
                entrypoint_file=file.name,
                execution_mode=mode,
                allowed_qpus=[resource.name],
                run_input_artifact_hash=artifact_hash
            )
        return WorkflowRun(workflow, version=algorithm.version, result=res)

    @staticmethod
    def _normalize_val(val: object) -> object:
        return val.value if isinstance(val, Enum) else val

    @classmethod
    def _check_algo_compatibility(
        cls, algorithm: Algorithm, q_spec: QpuSpec, debug: bool = False
    ) -> bool:
        """Check if algorithm constraints are satisfied by the hardware specification."""
        if algorithm.hash is None:
            debug_print(
                f"Algorithm [bold]{algorithm.version}[/bold] has no hash -> skipping constraint check",
                debug,
            )
            return True

        constraints: dict = {}
        collect_constraints(algorithm.hash, constraints)

        rows: list[tuple[str, str, str, str]] = []
        is_compatible = True

        for key, limit in constraints.items():
            limit_val = cls._normalize_val(limit)
            tr = SPEC_CONSTRAINTS.get(key)

            if not tr:
                rows.append(
                    (key, str(limit_val), "[dim]N/A[/dim]", "[yellow]SKIP[/yellow]")
                )
                continue

            raw_spec = getattr(q_spec, tr, None)
            if raw_spec is None:
                rows.append(
                    (key, str(limit_val), "[dim]None[/dim]", "[yellow]SKIP[/yellow]")
                )
                continue

            spec_val = cls._normalize_val(raw_spec)
            passed = (
                (spec_val >= limit_val)
                if key.startswith("min")
                else (spec_val == limit_val)
            )

            if passed:
                status = "[bold green]OK[/bold green]"
            else:
                status = "[bold red]FAIL[/bold red]"
                is_compatible = False

            rows.append((key, str(limit_val), str(spec_val), status))

        if debug:
            verdict = (
                "[bold green]COMPATIBLE[/bold green]"
                if is_compatible
                else "[bold red]REJECTED[/bold red]"
            )
            border = "green" if is_compatible else "red"
            table = Table(
                title=f"[bold]{algorithm.version}[/bold] on [magenta]{q_spec.model_name}[/magenta] -> {verdict}",
                show_header=True,
                header_style="bold white",
                border_style=border,
                expand=False,
            )
            table.add_column("Constraint", style="cyan")
            table.add_column("Required", justify="right")
            table.add_column("QPU Spec", justify="right")
            table.add_column("Status", justify="center")

            for row in rows:
                table.add_row(*row)

            CONSOLE.print(table)

        return is_compatible

    @staticmethod
    def login():
        pass

    @staticmethod
    def logout():
        pass

    @staticmethod
    def add():
        pass

    @staticmethod
    def delete():
        pass


def collect_constraints(
    node_hash: str,
    constraints: dict,
    visited: set[str] | None = None,
) -> None:
    if visited is None:
        visited = set()
    if node_hash in visited:
        return
    visited.add(node_hash)

    task = DISK.get_node_from_local(node_hash)
    for key, val in task.resources.quantum.to_dict().items():
        if val is None or val is False:
            continue
        if key not in constraints:
            constraints[key] = val
        elif key.startswith("max"):
            constraints[key] = min(constraints[key], val)
        elif key.startswith("min"):
            constraints[key] = max(constraints[key], val)

    for child_hash in task.children.values():
        collect_constraints(child_hash, constraints, visited)
