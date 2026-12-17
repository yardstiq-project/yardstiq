import typer
from .utils import resource_renderable, list_resources_table, console, err_console
from yardstiq.core.engine_selector import select_runner_engine
resource_cli = typer.Typer(
    name="resource", help="Resources for Yardstiq", no_args_is_help=True
)


@resource_cli.command("ls")
def list_resources(
    local: bool = typer.Option(
        False, "--local", "-l", help="Option to gather local resources"
    ),
):
    """Prints all resources available"""

    store = select_runner_engine()
    lst = store.list_provider_resources(local)
    if lst is None:
        err_console.print("[bold red]Error:[/bold red] Not connected to provider.")
        raise typer.Exit(code=1)
    elif not lst:
        err_console.print("[bold red]Error:[/bold red] No resources found.")
        raise typer.Exit(code=1)
    lst_info = store.list_resource_info(lst)
    table = list_resources_table(lst_info)
    console.print(table)



@resource_cli.command("info")
def resource_info(
    name: str = typer.Argument(..., help="Name of the resource to display"),
    local: bool = typer.Option(
        False, "--local", "-l", help="Option to gather local resources"
    ),
):
    """Prints specific resource available"""

    store = select_runner_engine()
    lst = store.list_provider_resources(local)
    if lst is None:
        err_console.print("[bold red]Error:[/bold red] Not connected to provider.")
        raise typer.Exit(code=1)
    elif not lst:
        err_console.print("[bold red]Error:[/bold red] No resources found.")
        raise typer.Exit(code=1)

    resource = next((element for element in lst if element.name == name), None)
    if not resource:
        err_console.print(
            f"[bold red]Error:[/bold red] No resources found with name : {name}."
        )
        raise typer.Exit(code=1)

    info = store.resource_info(resource)
    r_str = resource_renderable(info)
    console.print(r_str)

