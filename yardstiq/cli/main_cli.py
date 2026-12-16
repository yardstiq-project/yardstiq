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

from yardstiq.core.engine_selector import select_store_engine


class RegistrableItem(Protocol):
    """Contract for items (modules/algorithms) registered via the CLI."""

    name: str
    path: str | Path | None


T = TypeVar("T", bound=RegistrableItem)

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

    for module in module_files:  
        add_to_db(
            path=module,
            loader=load_modules,
            pusher=store.add_module,
            store=store,
            db_adder=add_module,
            requirements=["qiskit", "qall"],
            label="module",
        )  

    algorithm_files = sorted(
        f for d in folder.iterdir()
        if d.is_dir() and d.name != "00_module" and not d.name.startswith("__")
        for f in d.rglob("*.py")
        if f.name != "__init__.py"
    )

    for algorithm in algorithm_files:
        add_to_db(
            path=algorithm,
            loader=load_algorithms,
            pusher=store.add_algorithm,
            store=store,
            db_adder=add_algorithm,
            requirements=["qiskit", "qall"],
            label="algorithm",
        )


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

    ys_store_engine = select_store_engine()
    ys_runner_engine = select_runner_engine()

    if ys_store_engine is None or ys_runner_engine is None:
        _abort(f"Engines not found to run Yardstiq.")

    if not ys_runner_engine & ys_store_engine:
        _abort(f"Store Engine: {ys_store_engine.name} and Runner Engine: {ys_runner_engine.name} are not compatible")

    try:
        resource, constraint = ys_runner_engine.find_resource(workflow_info)
        if debug:
            summary = ys_runner_engine.resource_summary(resource)
            print_resource_summary(summary)

        compatible_algos: list[Compatibility] = compatibility_checker(
            workflow_info.instance.problem, constraint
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


def _register_items(
    items: Iterable[T],
    item_type: str,
    push_fn: Callable[[str, T, list[str]], str],
    add_fn: Callable[[T, str], bool],
) -> bool:
    """Push items to the Qall registry and register them in the local database."""
    had_errors = False

    for item in items:
        item_path = getattr(item, "path", None)
        source_dir = str(Path(item_path).parent) if item_path else "."

        with console.status(
            f"[cyan]Pushing [bold]{item.name}[/bold] to Qall registry...[/cyan]"
        ):
            try:
                item_hash = push_fn(source_dir, item, [])
            except Exception as e:
                err_console.print(
                    f"[bold yellow]Warning:[/bold yellow] Failed to push {item_type.lower()} "
                    f"[bold cyan]{item.name}[/bold cyan] to Qall registry: {e}"
                )
                had_errors = True
                continue

        try:
            added = add_fn(item, item_hash)
        except Exception as e:
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] Failed to save {item_type.lower()} "
                f"[bold cyan]{item.name}[/bold cyan] to local database: {e}"
            )
            had_errors = True
            continue

        if not added:
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] {item_type} [bold cyan]{item.name}[/bold cyan] "
                f"is already registered ([dim]{item_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{item.name}[/bold cyan] "
            f"to local database ([dim]{item_hash}[/dim])"
        )

    return had_errors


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

        table = Table(
            title=f"[bold]{element.name}[/bold] on [magenta]{resource_name}[/magenta] -> {verdict}",
            show_header=True,
            header_style="bold white",
            border_style=border,
            expand=False,
        )

        table.add_column("Constraint", style="cyan")
        table.add_column("Required", justify="right")
        table.add_column("QPU Spec", justify="right")
        table.add_column("Status", justify="center")

        for key, (required, qpu_spec, status) in element.constraints.items():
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
