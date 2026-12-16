import json
import uuid
from yardstiq.object import AlgorithmDef, Algorithm, ModuleDef, Module
from .utils import (
    _algorithm,
    _module,
    create_algorithm_dict,
    create_module_dict,
    determine_version,
)
import sqlite3

LOCAL_DB = "local_ys.db"

inst = sqlite3.connect(LOCAL_DB)
cursor = inst.cursor()

cursor.execute(
    """
CREATE TABLE IF NOT EXISTS algorithms (
    uuid TEXT PRIMARY KEY,
    problem TEXT NOT NULL,
    version TEXT NOT NULL,
    hash TEXT NOT NULL,
    constraints TEXT NOT NULL,
    storage TEXT NOT NULL
)
"""
)

cursor.execute(
    """
CREATE TABLE IF NOT EXISTS modules (
    uuid TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    hash TEXT NOT NULL,
    tags TEXT NOT NULL,
    constraints TEXT NOT NULL,
    storage TEXT NOT NULL
)
"""
)

inst.commit()


def add_algorithm(algorithm: AlgorithmDef, hash_value: str, constraints : dict, storage : str) -> str | None:
    if algorithm_hash_exists(hash_value):
        return None

    version = determine_version(
        algorithm.name, algorithm.version, get_algorithms_by_problem
    )

    algo_uuid = str(uuid.uuid4())
    constraints_dumps = json.dumps(constraints)
    cursor.execute(
        "INSERT INTO algorithms (uuid, problem, version, hash, constraints, storage) VALUES (?, ?, ?, ?, ?, ?)",
        (algo_uuid, algorithm.problem, version, hash_value, constraints_dumps, storage),
    )
    cursor.connection.commit()
    return algo_uuid


def add_module(module: ModuleDef, hash_value: str, constraints : dict, storage : str) -> str | None:
    if module_hash_exists(hash_value):
        return None

    version = determine_version(module.name, module.version, get_modules_by_name)

    tags = json.dumps(module.tags)
    constraint_dumps = json.dumps(constraints)
    module_uuid = str(uuid.uuid4())
    cursor.execute(
        "INSERT INTO modules (uuid, name, version, hash, tags, constraints, storage) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (module_uuid, module.name, version, hash_value, tags, constraint_dumps, storage),
    )
    cursor.connection.commit()
    return module_uuid


def clear_algorithm() -> None:
    cursor.execute("DELETE FROM algorithms")
    cursor.connection.commit()


def clear_module() -> None:
    cursor.execute("DELETE FROM modules")
    cursor.connection.commit()


def delete_module(module_uuid: str) -> bool:
    grouped = list_module_uuid(module_uuid)
    matches = [mod for mods in grouped.values() for mod in mods]
    if not matches:
        raise LookupError(f"No module found matching UUID '{module_uuid}'.")
    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous UUID '{module_uuid}': {len(matches)} modules match this prefix."
        )

    cursor.execute("DELETE FROM modules WHERE uuid = ?", (matches[0].id,))
    cursor.connection.commit()
    return cursor.rowcount > 0


def delete_algorithm(algorithm_uuid: str) -> bool:
    grouped = list_algorithm_uuid(algorithm_uuid)
    matches = [algo for algos in grouped.values() for algo in algos]
    if not matches:
        raise LookupError(f"No algorithm found matching UUID '{algorithm_uuid}'.")
    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous UUID '{algorithm_uuid}': {len(matches)} algorithms match this prefix."
        )

    cursor.execute("DELETE FROM algorithms WHERE uuid = ?", (matches[0].id,))
    cursor.connection.commit()
    return cursor.rowcount > 0


def list_algorithm_uuid(algorithm_uuid: str) -> dict[str, list[Algorithm]]:
    cursor.execute(
        "SELECT uuid, problem, version, hash, constraints, storage FROM algorithms WHERE uuid LIKE ?",
        (f"{algorithm_uuid}%",),
    )
    return create_algorithm_dict(cursor.fetchall())


def list_module_uuid(module_uuid: str) -> dict[str, list[Module]]:
    cursor.execute(
        "SELECT uuid, name, version, hash, tags, constraints, storage FROM modules WHERE uuid LIKE ?",
        (f"{module_uuid}%",),
    )
    return create_module_dict(cursor.fetchall())


def list_algorithms() -> dict[str, list[Algorithm]]:
    cursor.execute("SELECT uuid, problem, version, hash, constraints, storage FROM algorithms")
    return create_algorithm_dict(cursor.fetchall())


def list_modules() -> dict[str, list[Module]]:
    cursor.execute("SELECT uuid, name, version, hash, tags, constraints, storage FROM modules")
    return create_module_dict(cursor.fetchall())


def get_algorithms_by_problem(problem: str) -> list[Algorithm]:
    cursor.execute(
        "SELECT uuid, problem, version, hash, constraints, storage FROM algorithms WHERE problem = ?",
        (problem,),
    )
    return [_algorithm(row) for row in cursor.fetchall()]


def get_modules_by_name(name: str) -> list[Module]:
    cursor.execute(
        "SELECT uuid, name, version, hash, tags, constraints, storage FROM modules WHERE name = ?",
        (name,),
    )
    return [_module(row) for row in cursor.fetchall()]


def get_module(module_uuid: str) -> Module | None:
    cursor.execute(
        "SELECT uuid, name, version, hash, tags, constraints, storage FROM modules WHERE uuid = ?",
        (module_uuid,),
    )
    row = cursor.fetchone()
    return _module(row) if row else None


def get_algorithm(algorithm_uuid: str) -> Algorithm | None:
    cursor.execute(
        "SELECT uuid, problem, version, hash, constraints, storage FROM algorithms WHERE uuid = ?",
        (algorithm_uuid,),
    )
    row = cursor.fetchone()
    return _algorithm(row) if row else None


def algorithm_hash_exists(hash_value: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM algorithms WHERE hash = ? LIMIT 1",
        (hash_value,),
    )
    return cursor.fetchone() is not None


def module_hash_exists(hash_value: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM modules WHERE hash = ? LIMIT 1",
        (hash_value,),
    )
    return cursor.fetchone() is not None
