from pathlib import Path
from typing import Optional
import typer
from typing import Any

from yardstiq.algorithm import LIST_ALGORITHMS
from yardstiq.core.create_workflow import create_workflow_info
from yardstiq.core.engine_selector import select_engine
from yardstiq.database.data_base import (
    add_algorithm,
    add_module,
    clear_algorithm,
    clear_module,
)
from yardstiq.module import LIST_MODULES
from yardstiq.object.instance import Instance
from yardstiq.object import Engine
from yardstiq.registry.push_qall import push_algorithm_qall, push_module_qall

from .algorithm import algo_cli
from .module import module_cli
from .provider import provider_cli
from .resource import resource_cli
from .utils import console, create_config, debug_print, err_console

app = typer.Typer(
    name="ys",
    help="A Python tool for quantum benchmarking",
    no_args_is_help=True,
)

app.add_typer(resource_cli)
app.add_typer(module_cli)
app.add_typer(algo_cli)
app.add_typer(provider_cli)


@app.command("run")
def run(
    problem: str = typer.Argument(
        ..., help="Name of a problem category to be run by the benchmark"
    ),
    dataset: str = typer.Argument(..., help="URI of a dataset to use with the problem"),
    qpu: str = typer.Argument(..., help="Name of a QPU or emulator to run benchmark"),
    config: Optional[str] = typer.Option(
        None, "--config", "-c", help="Config option for execution"
    ),
    estimate: bool = typer.Option(
        False,
        "--estimate",
        "-e",
        hidden=True,
        help="Estimate resource cost without running the problem",
    ),
    engine: str = typer.Option(
        "qall",
        "--engine",
        help="Engine to use when running the workflow",
    ),
    debug: bool = typer.Option(False, "--debug", help="Print debug log info"),
    local: bool = typer.Option(False, "--local", "-l", help="Run the workflow locally"),
    classic_local: bool = typer.Option(
        False,
        "--classic-local",
        help="Run the workflow's classical part locally and use a remote QPU",
    ),
):
    """Run a specific problem with a dataset on a QPU/emulator.

    Example: ys run <problem> <dataset> <QPU> -c "max-shot 10"
    """
    if local and classic_local:
        err_console.print(
            "[bold red]Error:[/bold red] Please choose between '--local' and '--classic-local'."
        )
        raise typer.Exit(code=1)

    debug_print(f"Initiating compilation run for: {problem}, {dataset}, {qpu}", debug)

    try:
        parsed_instance = Instance(problem, dataset)
        debug_print(f"Instance parsed: {parsed_instance}", debug)

        parsed_config = create_config(config, qpu)
        debug_print(
            (
                f"Config used: {parsed_config}"
                if config
                else f"Using default config: {parsed_config}"
            ),
            debug,
        )
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    workflow_info = create_workflow_info(
        parsed_instance, parsed_config, local, classic_local
    )
    debug_print(f"Workflow created: {workflow_info}", debug)

    ys_engine = select_engine()
    if ys_engine is None:
        err_console.print("Error: No engine found to run Yardstiq")
        typer.Exit(code=1)

    try:
        resource = ys_engine.find_resource(workflow_info.config.hardware)
        workflow = ys_engine.find_workflow(workflow_info, resource)
        output = ys_engine.run()
    except Exception as e:
        pass


    workflow_run = create_workflowrun(workflow_info, debug)
    debug_print(f"Workflowrun executed: {workflow_run}", debug)

    if not workflow_run or not workflow_run.result or len(workflow_run.result) <= 1:
        err_console.print(
            "[bold red]Error:[/bold red] Failed while running workflow. See details above."
        )
        raise typer.Exit(code=1)

    console.print("[bold green]✔[/bold green] Workflow terminated run.")

    artefacts = workflow_run.result[1]
    if artefacts:
        for artefact in artefacts:
            console.print(f"---- Artefact: {artefact.hash}")


@app.command("init")
def init():
    """Initialize Yardstiq modules and algorithms."""
    had_errors = False

    for module in LIST_MODULES:
        source_dir = str(Path(module.path).parent) if module.path else "."
        with console.status(
            f"[cyan]Pushing [bold]{module.name}[/bold] to Qall registry...[/cyan]"
        ):
            try:
                module_hash = push_module_qall(source_dir, module, [])
            except Exception as e:
                err_console.print(
                    f"[bold yellow]Warning:[/bold yellow] Failed to push module [bold cyan]{module.name}[/bold cyan] "
                    f"to Qall registry: {e}"
                )
                had_errors = True
                continue

        if not add_module(module, module_hash):
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] Module [bold cyan]{module.name}[/bold cyan] is already registered "
                f"([dim]{module_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{module.name}[/bold cyan] to local database "
            f"([dim]{module_hash}[/dim])"
        )

    for algorithm in LIST_ALGORITHMS:
        source_dir = str(Path(algorithm.path).parent) if algorithm.path else "."
        with console.status(
            f"[cyan]Pushing [bold]{algorithm.name}[/bold] to Qall registry...[/cyan]"
        ):
            try:
                algo_hash = push_algorithm_qall(source_dir, algorithm, [])
            except Exception as e:
                err_console.print(
                    f"[bold yellow]Warning:[/bold yellow] Failed to push algorithm [bold cyan]{algorithm.name}[/bold cyan] "
                    f"to Qall registry: {e}"
                )
                had_errors = True
                continue

        if not add_algorithm(algorithm, algo_hash):
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] Algorithm [bold cyan]{algorithm.name}[/bold cyan] is already registered "
                f"([dim]{algo_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{algorithm.name}[/bold cyan] to local database "
            f"([dim]{algo_hash}[/dim])"
        )

    if had_errors:
        raise typer.Exit(code=1)


@app.command("reset")
def reset(
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt")
):
    """Reset the local database."""
    if not yes:
        typer.confirm(
            "This will clear all registered modules and algorithms. Continue?",
            abort=True,
        )
    clear_module()
    clear_algorithm()
    console.print("[bold green]✔[/bold green] Local database reset.")



def _get_workflow(engine : Engine, problem : str, resource : Any, debug : bool) -> Any:
    dct = engine.list_workflows()[problem]

    if dct is None:
        raise 

    


def _get_algorithm(
        problem: str, 
        resource: Any, 
        debug: bool = False
    ) -> Any:

        
        algorithms = list_algorithms()[problem]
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