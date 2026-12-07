import typer
from yardstiq.core.resource import list_provider_resources
from typing import Optional
from .utils import resource_renderable, list_resources_table, console

resource_cli = typer.Typer(
    name="resource", help="Resources for Yardstiq", no_args_is_help=True
)


@resource_cli.command("ls")
def list_resources(
    local: Optional[bool] = typer.Option(
        False, "--local", "-l", help="Option to gather local ressources"
    ),
):
    """Prints all resources available"""

    lst = list_provider_resources(local)
    if not lst:
        typer.echo("Error: No resources found")
        return
    table = list_resources_table(lst)
    console.print(table)


@resource_cli.command("info")
def list_resources(
    name: str = typer.Argument(..., help="Name of the resource to display"),
    local: Optional[bool] = typer.Option(
        False, "--local", "-l", help="Option to gather local ressources"
    ),
):
    """Prints specific resource available"""

    lst = list_provider_resources(local)
    if not lst:
        typer.echo("Error: No resources found")
        return
    resource = next((element for element in lst if element.name == name), None)
    if not resource:
        typer.echo(f"Can't find resource : {name}")
        return
    r_str = resource_renderable(resource)
    typer.echo(r_str)
