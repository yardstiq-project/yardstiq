# The Yardstiq Store

The **Store** is Yardstiq's central catalog of reusable computational building blocks (**Modules**). Instead of importing functions directly across scattered Python files, algorithms query the `Store` to assemble versioned, reproducible execution pipelines.

---

## How the Store Works

Every module added to Yardstiq is tracked in two places simultaneously:
1. **Qall Content-Addressed Registry**: Packages the module source and its Python `requirements`, returning an immutable cryptographic **Hash**.
2. **Local Yardstiq Database**: Indexes the module's **UUID (`ID`)**, lowercase **Name**, **Version**, **Tags** and **Hash** for fast lookup by both the `ys` CLI and the `yardstiq.sdk.Store` Python API.

> `Store` is a static metaclass interface (`from yardstiq.sdk import Store`) and **cannot be instantiated** (`Store()` raises a `TypeError`).

---

## Retrieving Modules in Python (`yardstiq.sdk.Store`)

When writing an `@algorithm`, you can pull registered modules from the `Store` using four lookup patterns depending on whether multiple versions of a module exist.

### 1. Direct Name Lookup (Single Version Registered)
If only one version of `create_matrix` is registered in the Store, look it up by key or attribute:

```python
from yardstiq.sdk import Store

# Dictionary-style lookup
matrix_mod = Store["create_matrix"]

# Attribute-style shortcut
matrix_mod = Store.create_matrix
```

> **Note on Ambiguity**: If multiple versions of `create_matrix` exist in the Store (e.g., `1.0` and `latest`), calling `Store["create_matrix"]` raises a `KeyError` prompting you to specify an explicit version or index:
> `KeyError: "Multiple versions found for 'create_matrix' (1.0, latest). Specify a version or index: Store['create_matrix', <version|index>]."`

### 2. Explicit Version Lookup (Recommended for Production Benchmarks)
Pin an exact module version using a `(name, version)` tuple:

```python
matrix_v1     = Store["create_matrix", "1.0"]
circuit_qaoa  = Store["create_circuit", "latest"]
```

### 3. Index-Based Lookup
Select a candidate version by its registration index (`int`) for a given module name:

```python
first_registered = Store["create_matrix", 0]
latest_registered = Store["create_matrix", -1]
```

### 4. Programmatic Discovery & Filtering (`Store.list`)
Filter modules dynamically inside Python by `name`, exact `version`, or required `tags` (subset match):

```python
# List every registered module in the Store
all_modules = Store.list()

# Filter modules matching a version AND a set of tags
qaoa_modules = Store.list(version="latest", tags=["qaoa", "circuit"])

# List all registered versions of a specific module
matrix_versions = Store.list(name="create_matrix")
```

---

## Exploring the Store via the CLI

Before writing an algorithm, inspect what is currently available in your local Store from your terminal:

```bash
# Display all modules grouped by name, with short IDs, versions, tags, and hashes
ys module ls

# Inspect UUID, registry hash, tags, and hardware constraints for a module
ys module info <uuid>
```

### Summary of Store Operations

| Action | CLI Command | Python SDK Equivalent |
| :--- | :--- | :--- |
| **Populate default Store** | `ys init` | — |
| **Register new modules** | `ys module add <file.py> [-r pkg]` | — |
| **List all Store entries** | `ys module ls` | `Store.list()` |
| **Fetch a single module** | `ys module info <uuid>` | `Store["<name>"]` or `Store["<name>", "<ver>"]` |
| **Remove one entry** | `ys module delete <uuid>` | — |
| **Wipe the entire Store** | `ys module clear --yes` | — |