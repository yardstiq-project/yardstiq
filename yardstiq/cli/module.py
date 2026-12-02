import typer
from rich import box
from rich.console import Console
from rich.table import Table

from yardstiq.database.data_base import clear_module, register_module, delete_module
from yardstiq.registry import module_database
from yardstiq.registry.push_qall import push_module_qall

from .utils import get_import_modules, load_file, module_info

module_cli = typer.Typer(
    name="module", help="Yardstiq's modules CLI", no_args_is_help=True
)

console = Console()
err_console = Console(stderr=True)


@module_cli.command("add")
def module_add(
    path: str = typer.Argument(..., help="Path to the file containing the module(s)"),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute module(s)"
    ),
):
    """Add a module to YS"""
    try:
        folder = load_file(path)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    modules = get_import_modules()
    if not modules:
        err_console.print(
            f"[bold red]Error:[/bold red] No modules found in file [cyan]{path}[/cyan]"
        )
        raise typer.Exit(code=1)

    for module in modules:
        with console.status(
            f"[cyan]Pushing [bold]{module.name}[/bold] to Qall registry...[/cyan]"
        ):
            module_hash = push_module_qall(folder, module, requirement)

        if not register_module(module, module_hash):
            err_console.print(
                f"[bold red]Error:[/bold red] Module [bold cyan]{module.name}[/bold cyan] is already registered "
                f"([dim]{module_hash}[/dim])"
            )
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{module.name}[/bold cyan] to local database "
            f"([dim]{module_hash}[/dim])"
        )


@module_cli.command("ls")
def list_module():
    """List all modules registered in Yardstiq"""
    lst = module_database.get_modules()

    if not lst or all(not modules for modules in lst.values()):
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

    for name, modules in lst.items():
        for idx, module in enumerate(modules):
            name_label = name if idx == 0 else ""
            module_id = getattr(module, "id", None)
            if module_id != "Not registered":
                id_display = str(module_id)[:8]
            else:
                id_display = "Not registered"
            version_display = str(getattr(module, "version", "-"))
            tags_display = (
                ", ".join(module.tags) if getattr(module, "tags", None) else "-"
            )
            hash_display = module.hash or "[italic yellow]not pushed[/italic yellow]"

            table.add_row(
                name_label,
                id_display,
                version_display,
                tags_display,
                hash_display,
            )
        table.add_section()

    console.print(table)


@module_cli.command("clear")
def clear_modules():
    """Clear all modules registered in Yardstiq"""
    clear_module()
    console.print(
        "[bold green]✔[/bold green] All registered modules have been cleared."
    )


@module_cli.command("info")
def module_info_(
    id: str = typer.Argument(..., help="ID or name of the module to inspect"),
):
    """Display module information of a specific module"""
    console.print(module_info(id))


@module_cli.command("delete")
def delete_module_(
    id: str = typer.Argument(..., help="ID of the module to delete"),
):
    """Clear specific module registered in Yardstiq"""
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
