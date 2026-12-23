import importlib.util
import inspect
import os
import shlex
import sys
from pathlib import Path
from types import ModuleType
from typing import Callable, Optional, Sequence, TypeVar, Any

import typer
from rich import box
from rich.columns import Columns
from rich.console import Console, Group, RenderableType
from rich.panel import Panel
from rich.table import Table

from yardstiq.database.data_base import (
    list_algorithm_uuid,
    list_module_uuid,
)
from yardstiq.object import AlgorithmDef, ModuleDef
from yardstiq.object.config import Config
from yardstiq.object.resource_info import ResourceInfo

from yardstiq.store import StoreEngine

ComponentT = TypeVar("ComponentT", ModuleDef, AlgorithmDef)

console = Console()
err_console = Console(stderr=True)

MODALITY_STYLES = {
    "gate_based": "cyan",
    "linear_optic": "bright_magenta",
    "analog": "dark_orange",
}


def create_config(raw: Optional[str], qpu: str) -> Config:
    """Parse config text into a Config structure."""
    if raw is None:
        return Config(qpu=qpu)

    tokens = shlex.split(raw)
    parsed_config: dict[str, str] = {}
    i = 0

    while i < len(tokens):
        token = tokens[i]
        if "=" in token:
            key, value = token.split("=", 1)
            parsed_config[key] = value
            i += 1
        elif i + 1 < len(tokens):
            parsed_config[token] = tokens[i + 1]
            i += 2
        else:
            raise typer.BadParameter(f"Missing a value for config key '{token}'")

    parsed_config["qpu"] = qpu
    return Config.from_dict(parsed_config)


def debug_print(msg: str, debug: bool) -> None:
    """Print debug message to stderr if debug is True."""
    if debug:
        err_console.print(f"[dim][DEBUG][/dim] {msg}")


def _import_py_module(abs_path: Path) -> ModuleType:
    module_name = f"_yardstiq_{abs_path.stem}_{abs(hash(abs_path))}"
    spec = importlib.util.spec_from_file_location(module_name, abs_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load file: {abs_path}")

    py_module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = py_module
    try:
        spec.loader.exec_module(py_module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return py_module


def _load_objects(file_path: str, target_cls: type[ComponentT]) -> list[ComponentT]:
    abs_path = Path(file_path).resolve()
    py_module = _import_py_module(abs_path)

    items = [
        obj
        for _, obj in inspect.getmembers(py_module)
        if isinstance(obj, target_cls)
        and obj.path
        and Path(obj.path).resolve() == abs_path
    ]
    items.sort(key=lambda item: item.function.__code__.co_firstlineno)
    return items


def load_modules(file_path: str) -> list[ModuleDef]:
    resolved_path = Path(file_path).resolve()
    if not resolved_path.exists():
        raise typer.BadParameter(f"File '{file_path}' does not exist.")
    if resolved_path.is_dir():
        raise typer.BadParameter(f"Path '{file_path}' is a directory, expected a file.")
    if not resolved_path.is_file():
        raise typer.BadParameter(f"Path '{file_path}' is not a valid file.")
    if not os.access(resolved_path, os.R_OK):
        raise typer.BadParameter(f"File '{file_path}' is not readable.")
    return _load_objects(file_path, ModuleDef)


def load_algorithms(file_path: str) -> list[AlgorithmDef]:
    return _load_objects(file_path, AlgorithmDef)


def _fmt_availability(avail: str) -> str:
    if avail == "available":
        return f"[bold green]{avail}[/]"
    if avail == "unavailable":
        return f"[bold red]{avail}[/]"
    if avail == "maintenance":
        return f"[bold yellow]{avail}[/]"
    return f"[dim]{avail}[/]"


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


def _fmt_modality(modality: str) -> str:
    if modality in ("unknown", "N/A", ""):
        return f"[dim]{modality or 'N/A'}[/]"
    style = MODALITY_STYLES.get(modality, "white")
    return f"[{style}]{modality}[/]"


def format_component_id(component_id: Optional[str]) -> str:
    """Format a module or algorithm ID for display."""
    if component_id and component_id != "Not registered":
        return str(component_id)[:8]
    return "Not registered"


def format_component_hash(component_hash: Optional[str]) -> str:
    """Format a module or algorithm hash for display."""
    return component_hash or "[italic yellow]not pushed[/italic yellow]"

def resource_renderable(res: ResourceInfo) -> RenderableType:
    """Build a Rich Renderable describing a single compute resource."""
    header = (
        f"[bold cyan]{res.info.name}[/] [dim]({res.info.id})[/]\n"
        f"[dim]Provider:[/] [bold]{res.info.provider or 'N/A'}[/]  |  "
        f"[dim]Region:[/] {_fmt_dim_unknown(res.info.region or 'N/A')}  |  "
        f"[dim]Availability:[/] {_fmt_availability(res.info.availability)}"
    )
    if res.info.description:
        header += f"\n[italic dim]{res.info.description}[/]"

    price_table = Table(show_header=False, box=None, padding=(0, 1))
    p = res.pricing.content
    for key, value in p.items():
        price_table.add_row(f"[dim]{key.replace('_', ' ').capitalize()}[/]", f"[green]{value:.4f} {res.pricing.currency}/h[/]")
    if not price_table.rows:
        price_table.add_row("[dim]Cost :[/]", "[green]Free / Included[/]")

    price_panel = Panel(
        price_table,
        title="[bold green]Pricing[/]",
        border_style="green",
        box=box.ROUNDED,
    )

    panels = []
    if res.qpu_specs:
        q = res.qpu_specs
        qpu_table = Table(show_header=False, box=None, padding=(0, 1))

        qpu_table.add_row("[dim]Model :[/]", f"[bold]{q.model_name or 'N/A'}[/]")
        qpu_table.add_row("[dim]Type :[/]", _fmt_qpu_type(q.type))
        qpu_table.add_row(
            "[dim]Qubits :[/]", f"[bold white on blue] {q.qubits_count} qubits [/]"
        )
        qpu_table.add_row("[dim]Modality :[/]", _fmt_modality(q.modality))
        qpu_table.add_row("[dim]Technology :[/]", _fmt_dim_unknown(q.technology))
        qpu_table.add_row("[dim]Topology :[/]", _fmt_dim_unknown(q.topology))
        qpu_table.add_row(
            "[dim]Limits :[/]",
            f"{q.shot_limit:,} shots | {q.ops_limit:,} ops".replace(",", " "),
        )
        qpu_table.add_row(
            "[dim]Features :[/]",
            f"MCM: {'[green]Yes[/]' if q.mcm else '[dim]No[/]'} | "
            f"Reset: {'[green]Yes[/]' if q.reset else '[dim]No[/]'} | "
            f"Bookable: {'[green]Yes[/]' if q.bookable else '[dim]No[/]'}",
        )
        if q.gateset:
            qpu_table.add_row("[dim]Gateset :[/]", f"[dim]{', '.join(q.gateset)}[/]")

        border = "yellow" if q.type == "physical" else "blue"
        panels.append(
            Panel(
                qpu_table,
                title=f"[bold {border}]QPU Spec[/]",
                border_style=border,
                box=box.ROUNDED,
            )
        )

    panels.append(price_panel)

    return Group(
        Panel(header, border_style="cyan", box=box.ROUNDED, expand=False),
        Columns(panels, equal=False, expand=False),
    )


def list_resources_table(lst: list[ResourceInfo]) -> Table:
    """Build a Rich Table of available compute resources."""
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

    available_resources = sorted(
        lst, key=lambda r: (r.qpu_specs.type if r.qpu_specs else "", r.info.name if r.info else "")
    )

    last_type = None
    for resource in available_resources:
        if resource.info and resource.qpu_specs:
            qpu_type = resource.qpu_specs.type
            modality = resource.qpu_specs.modality
            topology = resource.qpu_specs.topology
        else:
            qpu_type = modality = topology = "N/A"

        if last_type is not None and qpu_type != last_type:
            table.add_section()
        last_type = qpu_type

        table.add_row(
            resource.info.name,
            _fmt_availability(resource.info.availability),
            _fmt_dim_unknown(str(resource.info.provider)),
            _fmt_qpu_type(qpu_type),
            _fmt_modality(modality),
            _fmt_dim_unknown(topology),
        )

    return table


def _build_component_info(
    item_id: str,
    title: str,
    version: str,
    hash: Optional[str],
    constraints : dict,
    tags: Optional[list[str]] = None,
) -> RenderableType:

    header = (
        f"[bold cyan]{title}[/] [dim]({version})[/]\n"
        f"[dim]ID:[/] [bold]{item_id}[/]  |  "
        f"[dim]Hash:[/] {_fmt_dim_unknown(hash or 'Source (no hash)')}"
    )
    if tags:
        header += f"\n[dim]Tags:[/] [magenta]{', '.join(tags)}[/]"

    constraints_table = Table(show_header=False, box=None, padding=(0, 1))
    if constraints:
        for key, val in sorted(constraints.items()):
            label = key.replace("_", " ").capitalize()
            val_fmt = f"{val:,}".replace(",", " ") if isinstance(val, int) else str(val)
            style = "bold yellow" if key.startswith("max") else "bold cyan"
            constraints_table.add_row(f"[dim]{label} :[/]", f"[{style}]{val_fmt}[/]")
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

    return Group(
        Panel(header, border_style="cyan", box=box.ROUNDED, expand=False),
        constraints_panel,
    )


def algorithm_info(algorithm_id: str) -> Optional[RenderableType]:
    data = list_algorithm_uuid(algorithm_id)
    if not data:
        return None

    render = [
        _build_component_info(
            algorithm.id,
            algorithm.name,
            algorithm.version,
            algorithm.hash,
            algorithm.constraints,
            None,
        )
        for _, algorithms in data.items()
        for algorithm in algorithms
    ]
    return Group(*render)


def module_info(module_id: str) -> Optional[RenderableType]:
    data = list_module_uuid(module_id)
    if not data:
        return None
    render = [
        _build_component_info(
            item_id=module.id,
            title=module.name,
            version=module.version,
            hash=module.hash,
            tags=module.tags,
            constraints=module.constraints
        )
        for _, modules in data.items()
        for module in modules
    ]
    return Group(*render)


def add_to_db(
    source: str,
    loader: Callable[[str], list[Any]],
    pusher: Callable[[str, Any, list[str]], str],
    collector: Callable[[str], dict],
    db_type: str,
    db_adder: Callable[[Any, str, dict, str], str | None],
    requirements: list[str],
    label: str,
    module_name: list[str] = None,
    transform: Optional[Callable[[Any], Any]] = None,
) -> None:
    """Load, push to Qall registry, and save modules or algorithms to local DB."""
    try:
        items = loader(str(source), name = module_name) if module_name else loader(str(source))
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not items:
        err_console.print(
            f"[bold red]Error:[/bold red] No {label}s found in file [cyan]{source}[/cyan]"
        )
        raise typer.Exit(code=1)

    had_errors = False

    for item in items:
        if transform is not None:
            item = transform(item)

        try:
            with console.status(
                f"[cyan]Pushing [bold]{item.name}[/bold] to Qall registry...[/cyan]"
            ):
                item_hash = pusher(source, item, requirements)
                constraints = collector(item_hash)
        except Exception as e:
            err_console.print(
                f"[bold red]Error:[/bold red] Failed to push [bold cyan]{item.name}[/bold cyan]: {e}"
            )
            had_errors = True
            continue

        if not db_adder(item, item_hash, constraints, db_type):
            err_console.print(
                f"[bold yellow]Warning:[/bold yellow] {label.capitalize()} [bold cyan]{item.name}[/bold cyan] "
                f"is already registered ([dim]{item_hash}[/dim])"
            )
            had_errors = True
            continue

        console.print(
            f"[bold green]✔[/bold green] Successfully added [bold cyan]{item.name}[/bold cyan] "
            f"to local database ([dim]{item_hash}[/dim])"
        )

    if had_errors:
        raise typer.Exit(code=1)


def clear_db(
    yes: bool,
    clear_fn: Callable[[], None],
    label: str,
) -> None:
    """Ask confirmation (unless --yes) and clear all registered modules or algorithms."""
    if not yes:
        typer.confirm(
            f"This will clear all registered {label}s. Continue?",
            abort=True,
        )
    clear_fn()
    console.print(
        f"[bold green]✔[/bold green] All registered {label}s have been cleared."
    )


def delete_in_db(
    target_id: str,
    delete_fn: Callable[[str], bool],
    label: str,
) -> None:
    """Delete a single module or algorithm by ID or name."""
    try:
        res = delete_fn(target_id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not res:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] Could not delete {label} [cyan]{target_id}[/cyan]"
        )
        raise typer.Exit(code=1)

    console.print(
        f"[bold green]✔[/bold green] Successfully removed {label} [bold cyan]{target_id}[/bold cyan]"
    )


def show_db_info(
    target_id: str,
    info_fn: Callable[[str], Optional[RenderableType]],
    label: str,
) -> None:
    """Render and display details for a single module or algorithm."""
    try:
        info = info_fn(target_id)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not info:
        err_console.print(
            f"[bold yellow]Warning:[/bold yellow] {label.capitalize()} [cyan]{target_id}[/cyan] not found."
        )
        raise typer.Exit(code=1)

    console.print(info)



def quark_manager(
        push : Callable,
        create : Callable,
        collector : Callable,
        add : Callable,
        source : str,
        name : str,
        kwargs : dict,   
        quark_type : str,
):
    try : 
        items = push(source, name, kwargs)
    except Exception as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        err_console.print_exception(show_locals=True)  # show_locals est optionnel
        raise typer.Exit(code=1)
    
    for item in items:
                with console.status(
                                f"[cyan]Pushing Quark module[bold]{item.name}[/bold] to Qall registry...[/cyan]"
                            ):
                    elem = create(item.name, item.version)
                    constraints = collector(item.hash)
                    if add(elem, item.hash, constraints, quark_type) is None:
                        err_console.print(f"[bold red]Error:[/bold red] element {elem.name} is already registered in db.")
                        return
                
                console.print(
                    f"[bold green]✔[/bold green] Successfully added [bold cyan]{item.name}[/bold cyan] "
                    f"to local database ([dim]{item.hash}[/dim])"
                )
