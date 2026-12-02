import typer
from typing import Optional

from yardstiq.object.instance import Instance
from yardstiq.core.create_workflow import create_workflow_info
from yardstiq.core.create_workflowrun import create_workflowrun

from .utils import create_config, debug_print
from .resource import resource_cli
from .module import module_cli
from .algorithm import algo_cli
from .provider import provider_cli

app = typer.Typer(
    name="ys", help="A python tool for quantum benchmark", no_args_is_help=True
)

app.add_typer(resource_cli)
app.add_typer(module_cli)
app.add_typer(algo_cli)
app.add_typer(provider_cli)


@app.command("run")
def run(
    problem: str = typer.Argument(
        ..., help="Name of a problem category to be run by the benchmark"
    ),
    dataset: str = typer.Argument(..., help="Uri of a dataset to use with the problem"),
    qpu: str = typer.Argument(..., help="Name of a QPU or emulator to run benchmark"),
    config: Optional[str] = typer.Option(
        None, "--config", "-c", help="Config option for execution"
    ),
    estimate: Optional[bool] = typer.Option(
        False,
        "--estimate",
        "-e",
        help="Option to prevent from running problem and estimate resources cost",
    ),
    engine: Optional[str] = typer.Option(
        "qall",
        "--engine",
        help="Option so declare which engine to use when running workflow",
    ),
    debug: Optional[bool] = typer.Option(
        False, "--debug", help="Option to print log info"
    ),
    local: Optional[bool] = typer.Option(
        False, "--local", "-l", help="Option to run the workflow localy"
    ),
    classic_local: Optional[bool] = typer.Option(
        False,
        "--classic-local",
        "-cl",
        help="Option to run the workflow's classical part localy and use remote QPU",
    ),
):
    """Take a specific problem with a dataset and a QPU/EMU to run an instance.
    E.g.: ys run <problem> <data set> <QPU> -c "max-shot 10"
    """

    if local and classic_local:
        typer.echo("Error: Please chose between 'local' and 'partially local'")
        return

    debug_print(f"Initiating compilation run for: {problem}, {dataset}, {qpu}", debug)

    parsed_instance = Instance(problem, dataset)
    debug_print(f"Instance parsed: {parsed_instance}", debug)

    parsed_config = create_config(config, qpu)
    debug_print(
        (
            f"Config used : {parsed_config}"
            if config
            else f"Using default config : {parsed_config}"
        ),
        True,
    )

    workflow_info = create_workflow_info(
        parsed_instance, parsed_config, local, classic_local, debug
    )
    debug_print(f"Workflow created : {workflow_info}", debug)

    workflow_run = create_workflowrun(workflow_info, engine, debug)
    debug_print(f"Workflowrun executed : {workflow_run}", debug)
    if not workflow_run:
        typer.echo(
            "Error: error while running workflow. Please see above reason if any"
        )
        return
    typer.echo("Workflow terminated run.")
    if workflow_run.result[1]:
        for artefact in workflow_run.result[1]:
            typer.echo(f"---- Artefact : {artefact.hash}")
    # submission manager part
    debug_print(f"Workflowrun executed : {workflow_run}", debug)
