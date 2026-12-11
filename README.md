# Yardstiq

**Yardstiq** is a Python CLI (`ys`) and SDK for **application-level quantum benchmarking**.

Inspired by the **[QUARK](https://github.com/QUARK-framework/QUARK)** benchmarking philosophy, Yardstiq introduces a dedicated execution **Engine** currently powered by **[Qall](https://github.com/qall-project/qall)**. It enables quantum developers and researchers to evaluate domain-specific problems across versioned algorithms, reusable modules, local quantum emulators, and remote Quantum Processing Units (QPUs).

---

## Core Concepts

### Business Objects
* **Problem**: Formal, human-readable definition of a computational use case (e.g., `max_cut`, `tsp`, `sample_algo`).
* **Dataset**: Raw input data dedicated to a Problem (e.g., weighted graph JSON, molecular geometry).
* **Instance**: Combination of **1 Problem + 1 Dataset** representing the concrete benchmark target.
* **Algorithm**: Versioned resolution strategy for a Problem, implemented as an ordered `list[Module]` pulled from the **Store**.
* **Configuration**: Runtime and compilation hyperparameters passed at execution time (e.g., `-c "max-shot 10"`).

### Execution & Engine Objects
* **Store**: Central registry of reusable **Modules** backed by a local database and synchronized with the content-addressed **[Qall](https://github.com/qall-project/qall) Registry**.
* **Resource**: Target compute backend (physical QPU or local/cloud emulator) executing workflow tasks.
* **Provider**: Cloud or local execution service authenticated via `ys provider login`.
* **Workflow Run**: End-to-end execution of an *Instance + Configuration + Algorithm* on a compatible *Resource*, validating hardware constraints and producing reproducible artefacts.

---

## Ecosystem & Roadmap

While Yardstiq currently relies on **[Qall](https://github.com/qall-project/qall)** as its primary execution engine, its architecture is designed for modularity and broader ecosystem interoperability:

* **[QUARK](https://github.com/QUARK-framework/QUARK) Compatibility** *(Planned — not yet implemented)*: Direct compatibility with the QUARK framework is on our roadmap to bridge modules, pipeline definitions, and config workflows.
* **Pluggable Execution Engines**: Decoupling the engine layer to support execution backends beyond [Qall](https://github.com/qall-project/qall).
* **Additional Benchmarking Tools**: Future integration with established quantum benchmarking suites such as **[MQT Bench](https://github.com/munich-quantum-toolkit/bench)**.

---

## Installation

Yardstiq (`ys`) runs on **Python 3.13**. Currently, to install and use Yardstiq, clone the repository, create a Python 3.13 virtual environment, and install the package in editable mode:

```bash
git clone https://github.com/yardstiq-project/yardstiq.git
cd yardstiq

python3.13 -m venv .venv
source .venv/bin/activate

pip install -e .
```

---

## Quickstart local

### 1. Initialize the Local Workspace
Push and register Yardstiq's built-in modules and algorithms into the local database:
```bash
ys init
```

### 2. Inspect Local Resources, Store Modules, and Algorithms
```bash
ys resource ls --local
ys module ls
ys algorithm ls
```

### 3. Run a Local Benchmark
Combine a Problem and a Dataset into an Instance, automatically match a compatible versioned Algorithm, and execute it on a local emulator:
```bash
ys run <problem> <dataset> <QPU/EMU> --local --config "max-shot 10"
```

---

## Documentation Index

* **[01 — CLI Reference (`docs/01-cli-reference.md`)](docs/01-cli-reference.md)**: Workspace lifecycle (`init`, `reset`), `ys run` modes (`--local`, `--classic-local`, `--debug`), and `Makefile` automation.
* **[02 — The Store (`docs/02-store.md`)](docs/02-store.md)**: How the Store indexes modules, SDK lookup syntax (`Store[...]`), multi-version resolution, and tag filtering (`Store.list`).
* **[03 — Modules (`docs/03-modules.md`)](docs/03-modules.md)**: Writing `@module` functions, declaring hardware constraints, and the complete CLI lifecycle (`add` → `ls` → `info` → `delete`).
* **[04 — Algorithms (`docs/04-algorithms.md`)](docs/04-algorithms.md)**: Designing `@algorithm` pipelines from `ys module ls` to `ys algorithm add`, `ls`, `info`, and `ys run`.
* **[05 — Providers & Resources (`docs/05-providers-resources.md`)](docs/05-providers-resources.md)**: Authenticating with `ys provider login` and inspecting local or remote QPUs via `ys resource`.