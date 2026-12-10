from yardstiq.sdk.module import module
import qall
import qiskit
from qiskit import QuantumCircuit


@module(tags=["dense"], version="latest", requirements=["numpy"], min_qubits=2)
def create_matrix(dataset):
    import numpy as np

    size = max(max(u, v) for u, v, _ in dataset["content"]) + 1
    matrix = np.zeros((size, size))

    for u, v, weight in dataset["content"]:
        matrix[u, v] = weight
        matrix[v, u] = weight

    return matrix


@module(tags=["QAOA", "circuit"], version="latest", requirements=["qiskit", "numpy"])
def create_circuit(matrix):
    from qiskit.quantum_info import SparsePauliOp
    from qiskit.circuit.library import QAOAAnsatz
    import numpy as np
    from qiskit import transpile

    n_qubits = matrix.shape[0]
    pauli_list = []
    for i in range(n_qubits):
        for j in range(i + 1, n_qubits):
            if matrix[i, j] != 0:
                pauli_str = ["I"] * n_qubits
                pauli_str[i] = "Z"
                pauli_str[j] = "Z"
                pauli_list.append(("".join(pauli_str[::-1]), float(matrix[i, j])))

    hamiltonian = SparsePauliOp.from_list(pauli_list)
    ansatz = QAOAAnsatz(hamiltonian, reps=1)
    random_values = np.random.uniform(0, 2 * np.pi, ansatz.num_parameters)
    circuit = ansatz.assign_parameters(random_values)
    circuit = transpile(circuit, basis_gates=["rx", "ry", "rz", "cx", "h"])
    circuit.measure_all()
    return circuit


@module(version="latest")
def dataset_loader(config=None):
    if config is None:
        return 5
    else:
        return int(config)


@module(
    version="latest",
    tags=["local"],
)
def data_loading(n: int | None, densite=0.5):
    """
    Génère les données pour un graphe QAOA.

    :param n: La taille (nombre de nœuds ou qubits).
    :param densite: Probabilité (entre 0 et 1) d'avoir une connexion entre deux nœuds.
    :return: Dictionnaire contenant les métadonnées et la structure du graphe.
    """
    import random
    import hashlib
    import time

    content = []
    if n == None:
        n = 5

    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < densite:
                poids = round(random.uniform(0.5, 3.0), 1)
                content.append([i, j, poids])

    if not content and n > 1:
        content.append([0, 1, 1.0])

    hash_str = hashlib.md5(str(time.time()).encode()).hexdigest()[:6]

    data = {
        "version": "1.0",
        "hash": hash_str,
        "size": [n, len(content)],
        "content": content,
    }

    return data


@module(
    version="latest",
    tags=["local"],
    requirements=["qiskit", "qiskit-aer"],
)
def run_circuit(circuit):
    import qiskit
    
    data: qiskit.QuantumCircuit = circuit
    res = qall.sample(data, 30)
    return dict(res.get_counts())
