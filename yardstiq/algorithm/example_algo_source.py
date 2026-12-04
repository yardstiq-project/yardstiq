from yardstiq.sdk.algorithm import algorithm

from yardstiq.object import Module
from yardstiq.database.data_base import list_modules
from yardstiq.sdk import Store

@algorithm(
    problem="exemple_algorithm",
    version="1.0.0",
    requirements = ['qiskit', 'numpy']
)
def example_source(_) -> list[Module]:
    """ """

    dataset_loader = Store["dataset_loader"]
    data_loading = Store["data_loading"]
    matrix = Store["create_matrix"]
    create_circ = Store["create_circuit"]
    run = Store["run_circuit"]

    return [dataset_loader, data_loading, matrix, create_circ, run]
