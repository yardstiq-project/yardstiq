from dataclasses import replace
from pathlib import Path
from typing import Optional
import typer
from rich import box
from rich.table import Table

from yardstiq.store import QuarkStore

from yardstiq.database.data_base import (
    add_algorithm,
    clear_algorithm,
    delete_algorithm,
    list_algorithms,
)
from yardstiq.core.engine_selector import select_store_engine

from .utils import (
    add_to_db,
    algorithm_info,
    clear_db,
    console,
    delete_in_db,
    load_algorithms,
    show_db_info,
    quark_manager,
)

algo_cli = typer.Typer(
    name="algorithm", help="Yardstiq's algorithm CLI", no_args_is_help=True
)


@algo_cli.command("add", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def algorithm_add(
    ctx : typer.Context,
    problem: str = typer.Argument(..., help="Name of the problem to import"),
    source: str = typer.Argument(
        ...,
        help="Source of the algorithm(s) to import. Example: quark",
    ),
    requirement: list[str] = typer.Option(
        [], "--requirement", "-r", help="Dependencies needed to execute algorithm(s)"
    ),
    algorithm_type : Optional[str] = typer.Option(
        None, "--type", "-t", help="Select how to load algorithm. Default is Yardstiq's loader. Example: quark"
    ),
):
    """Import one or more algorithms to Yardstiq."""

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

    if algorithm_type == "quark":
        store = select_store_engine("quark")
        quark_manager(
            QuarkStore.add_quark_algorithm_config,
            QuarkStore.create_algorithm_quark,
            QuarkStore.collect_constraints,
            add_algorithm,
            source,
            problem,
            kwargs,
            QuarkStore.type.value
        )

    else:
        store = select_store_engine()

        add_to_db(
            source=source,
            loader=load_algorithms,
            pusher=store.add_algorithm,
            collector= store.collect_constraints,
            db_type= store.type.value,
            db_adder=add_algorithm,
            requirements=requirement,
            label="algorithm",
            transform=lambda algo: (
                replace(algo, problem=problem)
                if getattr(algo, "problem", None) is None
                else algo
            ),
        )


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
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Clear all algorithms registered in Yardstiq."""
    clear_db(yes=yes, clear_fn=clear_algorithm, label="algorithm")


@algo_cli.command("delete")
def delete_algorithm_(
    id: str = typer.Argument(..., help="ID or name of the algorithm to delete"),
):
    """Delete a specific algorithm registered in Yardstiq."""
    delete_in_db(target_id=id, delete_fn=delete_algorithm, label="algorithm")


@algo_cli.command("info")
def info_algorithm(
    id: str = typer.Argument(..., help="ID or name of the algorithm to inspect"),
):
    """Print algorithm-specific information."""
    show_db_info(target_id=id, info_fn=algorithm_info, label="algorithm")
