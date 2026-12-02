import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from rich import box

from yardstiq.database.data_base import (
    clear_algorithm,
    delete_algorithm,
    register_algorithm,
)
from yardstiq.registry import algorithm_database
from yardstiq.registry.push_qall import push_algorithm_qall

from .utils import algorithm_info, get_import_algorithm, load_file

algo_cli = typer.Typer(
    name="algorithm", help="Yardstiq's algorithm CLI", no_args_is_help=True
)

console = Console()
err_console = Console(stderr=True)


@algo_cli.command("add")
def algorithm_add(
    problem: str = typer.Argument(..., help="Name of the problem to import"),
    path: str = typer.Argument(..., help="Path to the file containing the problem"),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute module(s)"
    ),
):
    """Import algorithms to YS"""
    try:
        folder = load_file(path)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    algorithm = get_import_algorithm(problem)
    if not algorithm:
        err_console.print(
            f"[bold red]Error:[/bold red] No algorithms found under problem [cyan]{problem}[/cyan]"
        )
        raise typer.Exit(code=1)

    with console.status(
        f"[cyan]Pushing [bold]{algorithm.name}[/bold] to Qall registry...[/cyan]"
    ):
        algo_hash = push_algorithm_qall(folder, algorithm, requirement)

    if register_algorithm(algorithm, algo_hash) is None:
        err_console.print(
            f"[bold red]Error:[/bold red] Algorithm [bold cyan]{algorithm.name}[/bold cyan] is already registered "
            f"([dim]{algo_hash}[/dim])"
        )
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔[/bold green] Successfully added [bold cyan]{algorithm.name}[/bold cyan] to local database "
        f"([dim]{algo_hash}[/dim])"
    )


@algo_cli.command("ls")
def list_algo():
    """List all algorithms registered in Yardstiq"""
    lst = algorithm_database.get_algorithms()

    if not lst or all(not algos for algos in lst.values()):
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

    for problem, algorithms in lst.items():
        for idx, algorithm in enumerate(algorithms):
            problem_label = problem if idx == 0 else ""
            hash_display = algorithm.hash or "[italic yellow]not pushed[/italic yellow]"
            if algorithm.id != "Not registered":
                id_display = algorithm.id[:8]
            else:
                id_display = algorithm.id
            table.add_row(
                problem_label,
                id_display,
                algorithm.name,
                hash_display,
            )
        table.add_section()

    console.print(table)


@algo_cli.command("clear")
def clear_algos():
    """Clear all algorithms registered in Yardstiq"""
    clear_algorithm()
    console.print(
        "[bold green]✔[/bold green] All registered algorithms have been cleared."
    )


@algo_cli.command("delete")
def delete_algorithm_(
    id: str = typer.Argument(..., help="ID or name of the algorithm to delete"),
):
    """Clear specific algorithm registered in Yardstiq"""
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
    """Print algorithm specific information"""
    console.print(algorithm_info(id))
