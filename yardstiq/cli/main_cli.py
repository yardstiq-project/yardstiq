from typing import Optional
import typer

from yardstiq.algorithm import LIST_ALGORITHMS
from yardstiq.core.create_workflow import create_workflow_info
from yardstiq.core.create_workflowrun import create_workflowrun
from yardstiq.database.data_base import (
    clear_algorithm,
    clear_module,
    add_algorithm,
    add_module,
)
from yardstiq.module import LIST_MODULES
from yardstiq.object.instance import Instance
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
        help="Estimate resource cost without running the problem",
    ),
    engine: str = typer.Option(
        "qall",
        "--engine",
        help="Engine to use when running the workflow",
    ),
    debug: bool = typer.Option(
        False, "--debug", help="Print debug log info"
    ),
    local: bool = typer.Option(
        False, "--local", "-l", help="Run the workflow locally"
    ),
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

    parsed_instance = Instance(problem, dataset)
    debug_print(f"Instance parsed: {parsed_instance}", debug)

    parsed_config = create_config(config, qpu)
    debug_print(
        f"Config used: {parsed_config}"
        if config
        else f"Using default config: {parsed_config}",
        debug,
    )

    workflow_info = create_workflow_info(
        parsed_instance, parsed_config, local, classic_local, debug
    )
    debug_print(f"Workflow created: {workflow_info}", debug)

    # TODO: Handle `estimate` flag before/during workflow execution
    workflow_run = create_workflowrun(workflow_info, engine, debug)
    debug_print(f"Workflowrun executed: {workflow_run}", debug)

    if not workflow_run:
        err_console.print(
            "[bold red]Error:[/bold red] Failed while running workflow. See details above."
        )
        raise typer.Exit(code=1)

    console.print("[bold green]✔[/bold green] Workflow terminated run.")
    artefacts = workflow_run.result[1] if workflow_run.result else None
    if artefacts:
        for artefact in artefacts:
            typer.echo(f"---- Artefact: {artefact.hash}")


@app.command("init")
def init():
    """Initialize Yardstiq modules and algorithms."""
    for module in LIST_MODULES:
        with console.status(
            f"[cyan]Pushing [bold]{module.name}[/bold] to Qall registry...[/cyan]"
        ):
            module_hash = push_module_qall(".", module, [])

        if not add_module(module, module_hash):
            err_console.print(
                f"[bold red]Error:[/bold red] Module [bold cyan]{module.name}[/bold cyan] is already registered "
                f"([dim]{module_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{module.name}[/bold cyan] to local database "
            f"([dim]{module_hash}[/dim])"
        )

    for algorithm in LIST_ALGORITHMS:
        with console.status(
            f"[cyan]Pushing [bold]{algorithm.name}[/bold] to Qall registry...[/cyan]"
        ):
            algo_hash = push_algorithm_qall(".", algorithm, [])

        if not add_algorithm(algorithm, algo_hash):
            err_console.print(
                f"[bold red]Error:[/bold red] Algorithm [bold cyan]{algorithm.name}[/bold cyan] is already registered "
                f"([dim]{algo_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{algorithm.name}[/bold cyan] to local database "
            f"([dim]{algo_hash}[/dim])"
        )


@app.command("reset")
def reset(
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip confirmation prompt"
    )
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