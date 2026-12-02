import typer
import os
import importlib
import sys
from qall.core.registry import WorkflowSpec
from qall.object.resource import QpuSpec

from rich.console import Console, RenderableType, Group
from rich.panel import Panel
from rich.table import Table
from rich.columns import Columns
from rich.text import Text
from io import StringIO
from rich import box

from yardstiq.object.config import Config
from yardstiq.object import Algorithm, Module
from yardstiq.registry import algorithm_database, module_database
from yardstiq.database.data_base import get_algorithm, get_module
from yardstiq.engine.qall_engine import collect_constraints

from typing import Optional
from qall.object.resource import Resource, ResourceAvailability


def create_config(raw: Optional[str], qpu: str) -> Config:
    """Function to parse config text into Config structure"""
    if raw == None:
        return Config(hardware=qpu)

    lst = raw.split()
    if len(lst) % 2 != 0:
        raise typer.BadParameter("missing a key or a value in config")

    parsed_config = {}

    for i in range(0, len(lst) - 1, 2):
        if i + 1 < len(lst):
            key = lst[i]
            value = lst[i + 1]
            parsed_config[key] = value
    parsed_config["hardware"] = qpu
    return Config.from_dict(parsed_config)


def debug_print(msg: str, debug: bool):
    """Function to print debug message if debug is True"""
    if debug:
        typer.echo(msg)


def parse_extra_args(args: list[str]) -> dict[str, str]:
    """
    Parses arbitrary extra CLI option flags into a clean Python dictionary.
    Handles '--key=value', '--key value', and standalone boolean flags.
    Normalizes keys by removing leading dashes and replacing hyphens with underscores.

    Example:
        ['--project-id=123', '--secret-key', 'abc', '--verbose']
        -> {'project_id': '123', 'secret_key': 'abc', 'verbose': 'true'}
    """
    extra_dict = {}
    i = 0

    while i < len(args):
        arg = args[i]

        if arg.startswith("--"):
            # Clean the prefix and prepare the key
            clean_arg = arg.lstrip("-")

            if "=" in clean_arg:
                # Case A: Syntax option is '--key=value'
                key, val = clean_arg.split("=", 1)
                extra_dict[key.replace("-", "_")] = val
                i += 1
            else:
                # Case B: Syntax option is '--key value' or standalone flag
                key = clean_arg.replace("-", "_")

                # Check if the next argument exists and is a value (not another flag)
                if i + 1 < len(args) and not args[i + 1].startswith("-"):
                    extra_dict[key] = args[i + 1]
                    i += 2
                else:
                    # Fallback flag default value if standalone
                    extra_dict[key] = "true"
                    i += 1
        else:
            # Skip invalid positions or unformatted extra strings
            i += 1

    return extra_dict


def load_file(file_path: str) -> str:

    module_name = os.path.splitext(os.path.basename(file_path))[0]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load file : : {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return os.path.dirname(file_path)


def get_import_algorithm(problem: str) -> Algorithm | None:
    if algorithm_database[problem] == None:
        return None
    return algorithm_database[problem][-1]


def get_import_modules() -> list[Module]:
    return module_database.get_non_local()


def _render_to_str(*renderables: RenderableType, width: int = 120) -> str:
    buf = StringIO()
    console = Console(file=buf, force_terminal=True, width=width)
    for item in renderables:
        console.print(item)
    return buf.getvalue()


def _fmt_availability(avail: ResourceAvailability) -> str:
    val = avail.value
    if avail == ResourceAvailability.available:
        return f"[bold green]{val}[/]"
    return f"[dim]{val}[/]"


def _fmt_qpu_type(qpu_type: str) -> str:
    if qpu_type == "physical":
        return f"[bold yellow]{qpu_type}[/]"
    if qpu_type == "emulator":
        return f"[blue]{qpu_type}[/]"
    return f"[dim]{qpu_type}[/]"


def _fmt_dim_unknown(value: str, style: str = "") -> str:
    if value in ("unknown", "N/A", ""):
        return f"[dim]{value or 'N/A'}[/]"
    return f"[{style}]{value}[/]" if style else value


MODALITY_STYLES = {
    "gate_based": "cyan",
    "linear_optic": "bright_magenta",
    "analog": "dark_orange",
}


def _fmt_modality(modality: str) -> str:
    if modality in ("unknown", "N/A", ""):
        return f"[dim]{modality or 'N/A'}[/]"
    style = MODALITY_STYLES.get(modality, "white")
    return f"[{style}]{modality}[/]"


def resource_str(res: Resource) -> str:
    header = (
        f"[bold cyan]{res.name}[/] [dim]({res.id})[/]\n"
        f"[dim]Provider:[/] [bold]{res.provider or 'N/A'}[/]  |  "
        f"[dim]Region:[/] {_fmt_dim_unknown(res.region or 'N/A')}  |  "
        f"[dim]Availability:[/] {_fmt_availability(res.availability)}"
    )
    if res.description:
        header += f"\n[italic dim]{res.description}[/]"

    price_table = Table(show_header=False, box=None, padding=(0, 1))
    p = res.price
    if p.price_per_hour > 0:
        price_table.add_row(
            "[dim]Hour :[/]", f"[bold green]{p.price_per_hour:.2f} {p.currency}/h[/]"
        )
    if p.price_per_shot > 0:
        price_table.add_row(
            "[dim]Shot :[/]", f"[bold green]{p.price_per_shot:.5f} {p.currency}[/]"
        )
    if p.price_per_circuit > 0:
        price_table.add_row(
            "[dim]Circuit :[/]",
            f"[bold green]{p.price_per_circuit:.4f} {p.currency}[/]",
        )
    if not price_table.rows:
        price_table.add_row("[dim]Cost :[/]", "[green]Free / Included[/]")

    price_panel = Panel(
        price_table,
        title="[bold green]Pricing[/]",
        border_style="green",
        box=box.ROUNDED,
    )

    panels = []
    if res.qpu:
        q = res.qpu
        qpu_table = Table(show_header=False, box=None, padding=(0, 1))
        qpu_table.add_row("[dim]Model :[/]", f"[bold]{q.model_name or 'N/A'}[/]")
        qpu_table.add_row("[dim]Type :[/]", _fmt_qpu_type(q.type.value))
        qpu_table.add_row(
            "[dim]Qubits :[/]", f"[bold white on blue] {q.available_qubits} qubits [/]"
        )
        qpu_table.add_row("[dim]Modality :[/]", _fmt_modality(q.modality.value))
        qpu_table.add_row("[dim]Technology :[/]", _fmt_dim_unknown(q.technology.value))
        qpu_table.add_row("[dim]Topology :[/]", _fmt_dim_unknown(q.topology.value))
        qpu_table.add_row(
            "[dim]Limits :[/]",
            f"{q.max_shots:,} shots | {q.max_ops:,} ops".replace(",", " "),
        )
        qpu_table.add_row(
            "[dim]Features :[/]",
            f"MCM: {'[green]Yes[/]' if q.mcm_support else '[dim]No[/]'} | "
            f"Reset: {'[green]Yes[/]' if q.reset_support else '[dim]No[/]'} | "
            f"Bookable: {'[green]Yes[/]' if q.bookable else '[dim]No[/]'}",
        )
        if q.gateset:
            qpu_table.add_row("[dim]Gateset :[/]", f"[dim]{', '.join(q.gateset)}[/]")

        border = "yellow" if q.type.value == "physical" else "blue"
        panels.append(
            Panel(
                qpu_table,
                title=f"[bold {border}]QPU Spec[/]",
                border_style=border,
                box=box.ROUNDED,
            )
        )

    panels.append(price_panel)

    return _render_to_str(
        Panel(header, border_style="cyan", box=box.ROUNDED),
        Columns(panels, equal=False, expand=False),
    )


def list_ressource_str(lst: list[Resource]) -> str:
    table = Table(
        box=box.ROUNDED,
        border_style="cyan",
        header_style="bold white",
        row_styles=["", "on grey23"],
    )
    table.add_column("NAME", style="bold cyan", min_width=28)
    table.add_column("AVAILABILITY")
    table.add_column("PROVIDER")
    table.add_column("TYPE")
    table.add_column("MODALITY")
    table.add_column("TOPOLOGY")

    available_resources = [
        r for r in lst if r.availability == ResourceAvailability.available
    ]
    available_resources.sort(key=lambda r: (r.qpu.type.value if r.qpu else "", r.name))

    last_type = None
    for resource in available_resources:
        if resource.qpu:
            qpu_type = resource.qpu.type.value
            modality = resource.qpu.modality.value
            topology = resource.qpu.topology.value
        else:
            qpu_type = modality = topology = "N/A"

        if last_type is not None and qpu_type != last_type:
            table.add_section()
        last_type = qpu_type

        table.add_row(
            resource.name,
            _fmt_availability(resource.availability),
            _fmt_dim_unknown(str(resource.provider)),
            _fmt_qpu_type(qpu_type),
            _fmt_modality(modality),
            _fmt_dim_unknown(topology),
        )

    return _render_to_str(table)


def algorithm_info(algorithm_id: str) -> RenderableType:
    data = get_algorithm(algorithm_id)
    if not data:
        return Panel(
            f"[bold red]Algorithm '{algorithm_id}' not found.[/]",
            border_style="red",
            box=box.ROUNDED,
            expand=False,
        )

    renderables: list[RenderableType] = []

    for algo_id, problem, version, algo_hash in data:
        constraints: dict[str, int | float] = {}
        if algo_hash:
            collect_constraints(algo_hash, constraints)

        header = (
            f"[bold cyan]{problem}[/] [dim]({version})[/]\n"
            f"[dim]ID:[/] [bold]{algo_id}[/]  |  "
            f"[dim]Hash:[/] {_fmt_dim_unknown(algo_hash or 'Source (no hash)')}"
        )

        constraints_table = Table(show_header=False, box=None, padding=(0, 1))
        if constraints:
            for key, val in sorted(constraints.items()):
                label = key.replace("_", " ").capitalize()
                val_fmt = (
                    f"{val:,}".replace(",", " ") if isinstance(val, int) else str(val)
                )

                style = "bold yellow" if key.startswith("max") else "bold cyan"
                constraints_table.add_row(
                    f"[dim]{label} :[/]", f"[{style}]{val_fmt}[/]"
                )
        else:
            constraints_table.add_row(
                "[dim]Status :[/]", "[green]No hardware constraints[/]"
            )

        constraints_panel = Panel(
            constraints_table,
            title="[bold yellow]Hardware Constraints[/]",
            border_style="yellow",
            box=box.ROUNDED,
            expand=False,
        )

        renderables.append(
            Group(
                Panel(header, border_style="cyan", box=box.ROUNDED, expand=False),
                constraints_panel,
            )
        )

    return Group(*renderables)


def module_info(module_id: str) -> RenderableType:
    data = get_module(module_id)
    if not data:
        return Panel(
            f"[bold red]Module '{module_id}' not found.[/]",
            border_style="red",
            box=box.ROUNDED,
            expand=False,
        )

    renderables: list[RenderableType] = []

    for mod_id, name, version, mod_hash, tags in data:
        constraints: dict[str, int | float] = {}
        if mod_hash:
            collect_constraints(mod_hash, constraints)

        header = (
            f"[bold cyan]{name}[/] [dim]({version})[/]\n"
            f"[dim]ID:[/] [bold]{mod_id}[/]  |  "
            f"[dim]Hash:[/] {_fmt_dim_unknown(mod_hash or 'Source (no hash)')}"
        )

        constraints_table = Table(show_header=False, box=None, padding=(0, 1))
        if constraints:
            for key, val in sorted(constraints.items()):
                label = key.replace("_", " ").capitalize()
                val_fmt = (
                    f"{val:,}".replace(",", " ") if isinstance(val, int) else str(val)
                )

                style = "bold yellow" if key.startswith("max") else "bold cyan"
                constraints_table.add_row(
                    f"[dim]{label} :[/]", f"[{style}]{val_fmt}[/]"
                )
        else:
            constraints_table.add_row(
                "[dim]Status :[/]", "[green]No hardware constraints[/]"
            )

        constraints_panel = Panel(
            constraints_table,
            title="[bold yellow]Hardware Constraints[/]",
            border_style="yellow",
            box=box.ROUNDED,
            expand=False,
        )

        renderables.append(
            Group(
                Panel(header, border_style="cyan", box=box.ROUNDED, expand=False),
                constraints_panel,
            )
        )

    return Group(*renderables)
