from pathlib import Path
import typer
from rich import box
from rich.table import Table

from yardstiq.database.data_base import (
    add_module,
    clear_module,
    delete_module,
    list_modules,
)
from yardstiq.registry.push_qall import push_module_qall

from .utils import console, err_console, load_modules, module_info

module_cli = typer.Typer(
    name="module", help="Yardstiq's modules CLI", no_args_is_help=True
)


@module_cli.command("add")
def module_add(
    path: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        help="Path to the file containing the module(s)",
    ),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute module(s)"
    ),
):
    """Add one or more modules to Yardstiq."""
    try:
        lst_modules = load_modules(str(path))
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not lst_modules:
        err_console.print(
            f"[bold red]Error:[/bold red] No modules found in file [cyan]{path}[/cyan]"
        )
        raise typer.Exit(code=1)

    folder = str(path.parent)
    had_errors = False

    for module in lst_modules:
        try:
            with console.status(
                f"[cyan]Pushing [bold]{module.name}[/bold] to Qall registry...[/cyan]"
            ):
                module_hash = push_module_qall(folder, module, requirement)
        except Exception as e:
            err_console.print(
                f"[bold red]Error:[/bold red] Failed to push [bold cyan]{module.name}[/bold cyan]: {e}"
            )
            had_errors = True
            continue

        if not add_module(module, module_hash):
            err_console.print(
                f"[bold red]Error:[/bold red] Module [bold cyan]{module.name}[/bold cyan] is already registered "
                f"([dim]{module_hash}[/dim])"
            )
            had_errors = True
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{module.name}[/bold cyan] to local database "
            f"([dim]{module_hash}[/dim])"
        )

    if had_errors:
        raise typer.Exit(code=1)


@module_cli.command("ls")
def list_module():
    """List all modules registered in Yardstiq."""
    db_lst = list_modules()
    non_empty_groups = [
        (name, modules) for name, modules in (db_lst or {}).items() if modules
    ]

    if not non_empty_groups:
        console.print("[yellow]No modules registered in Yardstiq.[/yellow]")
        return

    table = Table(
        title="Registered Modules",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white",
        border_style="cyan",
        row_styles=["", "on grey23"],
    )
    table.add_column("Name", style="bold magenta")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Version", style="bold white", no_wrap=True)
    table.add_column("Tags", style="magenta")
    table.add_column("Hash", style="dim")

    for group_idx, (name, modules) in enumerate(non_empty_groups):
        if group_idx > 0:
            table.add_section()

        for idx, module in enumerate(modules):
            name_label = name if idx == 0 else ""
            module_id = getattr(module, "id", None)
            if module_id and module_id != "Not registered":
                id_display = str(module_id)[:8]
            else:
                id_display = "Not registered"

            version_display = str(getattr(module, "version", "-"))
            tags_display = (
                ", ".join(module.tags) if getattr(module, "tags", None) else "-"
            )
            hash_display = (
                getattr(module, "hash", None)
                or "[italic yellow]not pushed[/italic yellow]"
            )

            table.add_row(
                name_label,
                id_display,
                version_display,
                tags_display,
                hash_display,
            )

    console.print(table)


@module_cli.command("clear")
def clear_modules(
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip confirmation prompt"
    ),
):
    """Clear all modules registered in Yardstiq."""
    if not yes:
        typer.confirm(
            "This will clear all registered modules. Continue?",
            abort=True,
        )
    clear_module()
    console.print(
        "[bold green]✔[/bold green] All registered modules have been cleared."
    )


@module_cli.command("info")
def module_info_(
    id: str = typer.Argument(..., help="ID or name of the module to inspect"),
):
    """Display information about a specific module."""
    try:
        info = module_info(id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not info:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] Module [cyan]{id}[/cyan] not found."
        )
        raise typer.Exit(code=1)

    console.print(info)


@module_cli.command("delete")
def delete_module_(
    id: str = typer.Argument(..., help="ID of the module to delete"),
):
    """Delete a specific module registered in Yardstiq."""
    try:
        res = delete_module(id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not res:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] Could not delete module [cyan]{id}[/cyan]"
        )
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔[/bold green] Successfully removed module [bold cyan]{id}[/bold cyan]"
    )