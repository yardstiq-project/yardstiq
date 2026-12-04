from pathlib import Path
import typer
from rich import box
from rich.table import Table

from yardstiq.database.data_base import (
    add_algorithm,
    clear_algorithm,
    delete_algorithm,
    list_algorithms,
)
from yardstiq.registry.push_qall import push_algorithm_qall

from .utils import algorithm_info, console, err_console, load_algorithms

algo_cli = typer.Typer(
    name="algorithm", help="Yardstiq's algorithm CLI", no_args_is_help=True
)


@algo_cli.command("add")
def algorithm_add(
    problem: str = typer.Argument(..., help="Name of the problem to import"),
    path: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        help="Path to the file containing the algorithm(s)",
    ),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute algorithm(s)"
    ),
):
    """Import one or more algorithms to Yardstiq."""
    try:
        lst_algorithms = load_algorithms(str(path))
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not lst_algorithms:
        err_console.print(
            f"[bold red]Error:[/bold red] No algorithms found in [cyan]{path}[/cyan]"
        )
        raise typer.Exit(code=1)

    folder = str(path.parent)
    had_errors = False

    for algorithm in lst_algorithms:
        if getattr(algorithm, "problem", None) is None:
            algorithm.problem = problem

        try:
            with console.status(
                f"[cyan]Pushing [bold]{algorithm.name}[/bold] to Qall registry...[/cyan]"
            ):
                algo_hash = push_algorithm_qall(folder, algorithm, requirement)
        except Exception as e:
            err_console.print(
                f"[bold red]Error:[/bold red] Failed to push [bold cyan]{algorithm.name}[/bold cyan]: {e}"
            )
            had_errors = True
            continue

        if add_algorithm(algorithm, algo_hash) is None:
            err_console.print(
                f"[bold red]Error:[/bold red] Algorithm [bold cyan]{algorithm.name}[/bold cyan] is already registered "
                f"([dim]{algo_hash}[/dim])"
            )
            had_errors = True
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{algorithm.name}[/bold cyan] to local database "
            f"([dim]{algo_hash}[/dim])"
        )

    if had_errors:
        raise typer.Exit(code=1)


@algo_cli.command("ls")
def list_algo():
    """List all algorithms registered in Yardstiq."""
    lst = list_algorithms()
    non_empty_groups = [
        (problem, algos) for problem, algos in (lst or {}).items() if algos
    ]

    if not non_empty_groups:
        console.print("[yellow]No algorithms registered in Yardstiq.[/yellow]")
        return

    table = Table(
        title="Registered Algorithms",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white",
        border_style="cyan",
        row_styles=["", "on grey23"],
    )
    table.add_column("Problem", style="bold magenta")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold white")
    table.add_column("Hash", style="dim")

    for group_idx, (problem, algorithms) in enumerate(non_empty_groups):
        if group_idx > 0:
            table.add_section()

        for idx, algorithm in enumerate(algorithms):
            problem_label = problem if idx == 0 else ""
            hash_display = (
                getattr(algorithm, "hash", None)
                or "[italic yellow]not pushed[/italic yellow]"
            )
            algo_id = getattr(algorithm, "id", None)
            if algo_id and algo_id != "Not registered":
                id_display = str(algo_id)[:8]
            else:
                id_display = "Not registered"

            table.add_row(
                problem_label,
                id_display,
                algorithm.name,
                hash_display,
            )

    console.print(table)


@algo_cli.command("clear")
def clear_algos(
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip confirmation prompt"
    ),
):
    """Clear all algorithms registered in Yardstiq."""
    if not yes:
        typer.confirm(
            "This will clear all registered algorithms. Continue?",
            abort=True,
        )
    clear_algorithm()
    console.print(
        "[bold green]✔[/bold green] All registered algorithms have been cleared."
    )


@algo_cli.command("delete")
def delete_algorithm_(
    id: str = typer.Argument(..., help="ID or name of the algorithm to delete"),
):
    """Delete a specific algorithm registered in Yardstiq."""
    try:
        res = delete_algorithm(id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not res:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] Could not delete algorithm [cyan]{id}[/cyan]"
        )
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔[/bold green] Successfully removed algorithm [bold cyan]{id}[/bold cyan]"
    )


@algo_cli.command("info")
def info_algorithm(
    id: str = typer.Argument(..., help="ID or name of the algorithm to inspect"),
):
    """Print algorithm-specific information."""
    try:
        info = algorithm_info(id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not info:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] Algorithm [cyan]{id}[/cyan] not found."
        )
        raise typer.Exit(code=1)

    console.print(info)
