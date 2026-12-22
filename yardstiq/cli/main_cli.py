from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NoReturn, Protocol, TypeVar
from importlib.resources import files

import typer
from rich.panel import Panel
from rich.table import Table


from yardstiq.core.create_workflow import create_workflow_info
from yardstiq.core.engine_selector import select_runner_engine, select_store_engine
from yardstiq.database.data_base import (
    add_algorithm,
    add_module,
    clear_algorithm,
    clear_module,
)
from yardstiq.object import Compatibility
from yardstiq.object.instance import Instance
from yardstiq.core.check_compatibility import compatibility_checker
from .algorithm import algo_cli
from .module import module_cli
from .provider import provider_cli
from .resource import resource_cli
from .utils import console, create_config, debug_print, err_console, add_to_db, load_algorithms, load_modules


class RegistrableItem(Protocol):
    """Contract for items (modules/algorithms) registered via the CLI."""

    name: str
    path: str | Path | None


app = typer.Typer(
    name="ys",
    help="A Python tool for quantum benchmarking",
    no_args_is_help=True,
)

app.add_typer(resource_cli)
app.add_typer(module_cli)
app.add_typer(algo_cli)
app.add_typer(provider_cli)


def _abort(
    message: str,
    *,
    debug: bool = False,
    exc: BaseException | None = None,
) -> NoReturn:
    """Print a formatted error message and exit with status code 1."""
    err_console.print(f"[bold red]Error:[/bold red] {message}")
    if debug and exc is not None:
        err_console.print_exception()
    raise typer.Exit(code=1) from exc


@app.command("init")
def init() -> None:
    """Initialize Yardstiq modules and algorithms."""
    folder = Path(str(files("yardstiq").joinpath("problem")))

    module_files = sorted(
        f for f in (folder / "00_module").rglob("*.py")
        if f.name != "__init__.py"
    )

    store = select_store_engine()
    had_errors = False

    for module in module_files:
        try:
            add_to_db(
                source=str(module),
                loader=load_modules,
                pusher=store.add_module,
                collector=store.collect_constraints,
                db_type=store.type.value,
                db_adder=add_module,
                requirements=["qiskit", "qall"],
                label="module",
            )
        except typer.Exit as e:
            if e.exit_code != 0:
                had_errors = True
        except Exception as e:
            had_errors = True
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] Failed to import module [cyan]{module}[/cyan]: {e}"
            )

    algorithm_files = sorted(
        f for d in folder.iterdir()
        if d.is_dir() and d.name != "00_module" and not d.name.startswith("__")
        for f in d.rglob("*.py")
        if f.name != "__init__.py"
    )

    for algorithm in algorithm_files:
        try:
            add_to_db(
                source=str(algorithm),
                loader=load_algorithms,
                pusher=store.add_algorithm,
                collector=store.collect_constraints,
                db_adder=add_algorithm,
                db_type=store.type.value,
                requirements=["qiskit", "qall"],
                label="algorithm",
            )
        except typer.Exit as e:
            if e.exit_code != 0:
                had_errors = True
        except Exception as e:
            had_errors = True
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] Failed to import algorithm [cyan]{algorithm}[/cyan]: {e}"
            )

    if had_errors:
        raise typer.Exit(code=1)


@app.command("run")
def run(
    problem: str = typer.Argument(
        ..., help="Name of a problem category to be run by the benchmark"
    ),
    dataset: str = typer.Argument(..., help="URI of a dataset to use with the problem"),
    qpu: str = typer.Argument(..., help="Name of a QPU or emulator to run benchmark"),
    config: str | None = typer.Option(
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
) -> None:
    """Run a specific problem with a dataset on a QPU/emulator.

    Example: ys run <problem> <dataset> <QPU> -c "max-shot 10"
    """
    if local and classic_local:
        _abort("Please choose between '--local' and '--classic-local'.")

    if estimate:
        _abort("Resource estimation ('--estimate') is not implemented yet.")

    debug_print(f"Initiating compilation run for: {problem}, {dataset}, {qpu}", debug)

    try:
        parsed_instance = Instance(problem, dataset)
        debug_print(f"Instance parsed: {parsed_instance}", debug)

        parsed_config = create_config(config, qpu)
        config_prefix = "Config used" if config else "Using default config"
        debug_print(f"{config_prefix}: {parsed_config}", debug)

        workflow_info = create_workflow_info(
            parsed_instance, parsed_config, local, classic_local
        )
        debug_print(f"Workflow created: {workflow_info}", debug)
    except typer.Exit:
        raise
    except Exception as e:
        _abort(str(e), debug=debug, exc=e)

    ys_runner_engine = select_runner_engine()

    if  ys_runner_engine is None:
        _abort(f"Engines not found to run Yardstiq.")

    try:
        resource, constraint = ys_runner_engine.find_resource(workflow_info)
        if debug:
            summary = ys_runner_engine.resource_summary(resource)
            print_resource_summary(summary)

        compatible_algos: list[Compatibility] = compatibility_checker(
            workflow_info.instance.problem, constraint, ys_runner_engine.type
        )
        if debug:
            print_compatibility(compatible_algos, workflow_info.config.qpu)

        algorithm = ys_runner_engine.select_algorithm(compatible_algos)
        if algorithm is None:
            _abort(f"No compatible algorithm found for '{problem}' on '{qpu}'.")

        debug_print(
            f"Algorithm selected: [bold green]{algorithm.name}[/bold green] (hash: [dim]{algorithm.hash}[/dim])",
            debug,
        )

        output = ys_runner_engine.run(workflow_info, algorithm, resource)
    except typer.Exit:
        raise
    except Exception as e:
        _abort(str(e), debug=debug, exc=e)

    if not output or not output.result or len(output.result) < 2:
        _abort("Failed while running workflow. See details above.")

    _, artefacts, *_ = output.result
    console.print("[bold green]✔[/bold green] Workflow terminated run.")

    if artefacts:
        for artefact in artefacts:
            console.print(f"---- Artefact: {artefact.hash}")

@app.command("reset")
def reset(
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Reset the local database."""
    if not yes:
        typer.confirm(
            "This will clear all registered modules and algorithms. Continue?",
            abort=True,
        )
    clear_module()
    clear_algorithm()
    console.print("[bold green]✔[/bold green] Local database reset.")


def print_compatibility(
    compatibilities: list[Compatibility], resource_name: str
) -> None:
    """Render a Rich table of QPU constraints for each candidate algorithm."""
    for element in compatibilities:
        verdict = (
            "[bold green]COMPATIBLE[/bold green]"
            if element.status
            else "[bold red]REJECTED[/bold red]"
        )
        border = "green" if element.status else "red"

        storage_info = element.constraints.get("Storage type")
        if storage_info is not None:
            algo_storage, runner_storage, storage_status = storage_info
            if "FAIL" in str(storage_status):
                console.print(
                    Panel(
                        f"Cant run algorithm because Runner engine needs "
                        f"[bold cyan]{runner_storage}[/bold cyan] "
                        f"but algorithm is saved as "
                        f"[bold yellow]{algo_storage}[/bold yellow]",
                        title=f"[bold]{element.name}[/bold] on [magenta]{resource_name}[/magenta] -> {verdict}",
                        border_style="red",
                        expand=False,
                    )
                )
                continue

        table = Table(
            title=f"[bold]{element.name}[/bold] on [magenta]{resource_name}[/magenta] -> {verdict}",
            show_header=True,
            header_style="bold white",
            border_style=border,
            expand=False,
        )

        table.add_column("Constraint", style="cyan")
        table.add_column("Algorithm", justify="right")
        table.add_column("QPU Spec", justify="right")
        table.add_column("Status", justify="center")

        for key, (required, qpu_spec, status) in element.constraints.items():
            if key == "Storage type":
                continue
            table.add_row(key, str(required), str(qpu_spec), str(status))

        console.print(table)


def print_resource_summary(summary_rows: list[tuple[str, str]]) -> None:
    """Render a Rich panel summarizing the selected resource."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", justify="right")
    grid.add_column()

    for label, value in summary_rows:
        grid.add_row(str(label), str(value))

    console.print(
        Panel(
            grid,
            title="[bold]Selected Resource[/bold]",
            border_style="cyan",
            expand=False,
        )
    )
