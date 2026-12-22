from typing import Optional
import typer
from rich import box
from rich.table import Table

from yardstiq.database.data_base import (
    add_module,
    clear_module,
    delete_module,
    list_modules,
)

from yardstiq.core.engine_selector import select_store_engine
from yardstiq.store import QuarkStore


from .utils import (
    clear_db,
    console,
    delete_in_db,
    load_modules,
    module_info,
    add_to_db,
    show_db_info,
    err_console
)

module_cli = typer.Typer(
    name="module", help="Yardstiq's modules CLI", no_args_is_help=True
)


@module_cli.command("add", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def module_add(
    ctx : typer.Context,
    source: str = typer.Argument(
        ...,
        help="Source of the module(s) to import. Example: quark",
    ),
    module_name: str = typer.Option(
        None, "--name", "-n", help="Name of the module to import"
    ),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute module(s)"
    ),
    module_type : Optional[str] = typer.Option(
        None, "--type", "-t", help="Select how to load module. Default is Yardstiq's loader. Example: quark"
    ),
):
    """Add one or more modules to Yardstiq."""

    kwargs = {}
    for elem in ctx.args:
        if elem.startswith("--"):
            if "=" in elem:
                key_value = elem[2:].split("=", 1)
                if len(key_value) == 2:
                    key, value = key_value
                    kwargs[key] = value
            else:
                raise typer.BadParameter(f"Invalid argument format: {elem}. Expected --key=value.")


    if module_type == "quark":
        if module_name is None:
            raise typer.BadParameter(f"Usage error: Please provide module names when using Quark")
        try :
            dags = QuarkStore.add_quark_module(source, module_name, kwargs)
            version = "preprocess"
            for dag in dags:
                with console.status(
                                f"[cyan]Pushing Quark module[bold]{module_name}[/bold] to Qall registry...[/cyan]"
                            ):
                    mod = QuarkStore.create_module_quark(module_name, version)
                    constraints = QuarkStore.collect_constraints(dag)
                    add_module(mod, dag, constraints, QuarkStore.type.value)
                console.print(
                    f"[bold green]✔[/bold green] Successfully added [bold cyan]{module_name}[/bold cyan] "
                    f"to local database ([dim]{dag}[/dim])"
                )
                version = "postprocess"

        except Exception as e:
            err_console.print(f"[bold red]Error:[/bold red] {e}")
            err_console.print_exception(show_locals=True)  # show_locals est optionnel
            raise typer.Exit(code=1)

    else :
        store = select_store_engine()

        add_to_db(
            source=source,
            loader=load_modules,
            pusher=store.add_module,
            collector=store.collect_constraints,
            db_type=store.type.value,
            db_adder=add_module,
            requirements=requirement,
            label="module",
            module_name=module_name,
        )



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
    table.add_column("Store type", style="cyan")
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

            store_type = getattr(module, "storage", None)
            if store_type is None:
                store_type = "Undefined"

            hash_display = (
                getattr(module, "hash", None)
                or "[italic yellow]not pushed[/italic yellow]"
            )

            table.add_row(
                name_label,
                id_display,
                version_display,
                tags_display,
                store_type,
                hash_display,
            )

    console.print(table)


@module_cli.command("clear")
def clear_modules(
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Clear all modules registered in Yardstiq."""
    clear_db(yes=yes, clear_fn=clear_module, label="module")


@module_cli.command("info")
def module_info_(
    id: str = typer.Argument(..., help="ID or name of the module to inspect"),
):
    """Display information about a specific module."""
    show_db_info(target_id=id, info_fn=module_info, label="module")


@module_cli.command("delete")
def delete_module_(
    id: str = typer.Argument(..., help="ID or name of the module to delete"),
):
    """Delete a specific module registered in Yardstiq."""
    delete_in_db(target_id=id, delete_fn=delete_module, label="module")
