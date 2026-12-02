from yardstiq.registry import module_database
from yardstiq.sdk.algorithm import algorithm

from qall.object.resource import QpuModality, QpuTopology
from yardstiq.object import Module


@algorithm(
    problem="exemple_algorithm",
    version="1.0.0",
    qall_args={"requirements" : ['qiskit', 'numpy']}
)
def example_source(_) -> list[Module]:
    """ """

    # modules
    dataset_loader = module_database["dataset_loader"]
    data_loading = module_database["data_loading"]

    matrix = module_database["create_matrix"]
    create_circ = module_database["create_circuit"]
    run = module_database["run_circuit"]

    return [dataset_loader, data_loading, matrix, create_circ, run]
