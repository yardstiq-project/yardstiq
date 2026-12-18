from typing import Optional
import qall
import typer

from yardstiq.core.engine_selector import select_runner_engine

from .utils import console, err_console

provider_cli = typer.Typer(
    name="provider",
    help="Configure compute provider environments",
    no_args_is_help=True,
)


@provider_cli.command(
    "login",
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)
def login(
    ctx: typer.Context,
    provider_name: str = typer.Argument(
        ...,
        help="Name of the cloud provider (e.g., scaleway, braket, qbraid, azure...).",
    ),
    registry_domain: Optional[str] = typer.Option(
        None,
        "--registry",
        "-r",
        help="Domain URI of the content-addressed registry server.",
    ),
):
    """Authenticate against a provider and optionally a Qall registry.

    Examples:
        ys provider login scaleway --project-id=XYZ --secret-key=ABC
        ys provider login scaleway  (prompts for required credentials interactively)
    """
    creds = parse_extra_args(ctx.args)

    try:
        client = qall.core.get_provider_client_by_name(provider_name)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    fields = client.get_credential_fields() or []

    if fields:
        for field in fields:
            key_name = field["name"]
            if not creds.get(key_name):
                creds[key_name] = typer.prompt(
                    field["prompt"],
                    hide_input=field.get("hide_input", False),
                )
    elif not creds:
        err_console.print(
            "[bold yellow]Warning:[/bold yellow] No credential flags passed (e.g., --api-key=XYZ)."
        )

    runner = select_runner_engine()

    try:
        authenticated = runner.login(provider_name, credentials=creds)
        if not authenticated:
            err_console.print(
                f"[bold red]Error:[/bold red] Failed to authenticate on [bold cyan]{provider_name}[/bold cyan]."
            )
            raise typer.Exit(code=1)

        console.print(
            f"[bold green]✔[/bold green] Successfully authenticated on [bold cyan]{provider_name}[/bold cyan]."
        )
    except typer.Exit:
        raise
    except Exception as e:
        err_console.print(
            f"[bold red]Error:[/bold red] Failed to login to [bold cyan]{provider_name}[/bold cyan]: {e}"
        )
        raise typer.Exit(code=1)

    if registry_domain:
        try:
            qall.core.login_registry(registry_domain=registry_domain, credentials=creds)
            console.print(
                f"[bold green]✔[/bold green] Successfully authenticated on [bold cyan]{registry_domain}[/bold cyan]."
            )
        except Exception as e:
            err_console.print(
                f"[bold red]Error:[/bold red] Failed to login to [bold cyan]{registry_domain}[/bold cyan]: {e}"
            )
            raise typer.Exit(code=1)


@provider_cli.command("logout")
def logout():
    """Log out from the currently active compute provider."""

    runner = select_runner_engine()

    old_provider = runner.logout()

    if old_provider:
        console.print(
            f"[bold green]✔[/bold green] Dropped provider credentials successfully from [bold cyan]{old_provider}[/bold cyan]."
        )
    else:
        console.print("[yellow]Already logged out.[/yellow]")


def parse_extra_args(args: list[str]) -> dict[str, str]:
    """Parse arbitrary '--key=value', '--key value', and '--flag' CLI arguments."""
    extra_dict: dict[str, str] = {}
    i = 0

    while i < len(args):
        arg = args[i]

        if arg.startswith("--") and len(arg) > 2:
            clean_arg = arg[2:]

            if "=" in clean_arg:
                key, val = clean_arg.split("=", 1)
                extra_dict[key.replace("-", "_")] = val
                i += 1
            else:
                key = clean_arg.replace("-", "_")
                if i + 1 < len(args) and not args[i + 1].startswith("--"):
                    extra_dict[key] = args[i + 1]
                    i += 2
                else:
                    extra_dict[key] = "true"
                    i += 1
        else:
            i += 1

    return extra_dict
