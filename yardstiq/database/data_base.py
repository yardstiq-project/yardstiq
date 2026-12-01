import json
import sqlite3
import uuid
from yardstiq.object import Algorithm, Module
from . import cursor


def register_algorithm(algorithm: Algorithm, hash_value: str) -> str | None:
    if algorithm_hash_exists(hash_value):
        return None

    algo_uuid = str(uuid.uuid4())
    cursor.execute(
        "INSERT INTO algorithms (uuid, problem, version, hash) VALUES (?, ?, ?, ?)",
        (algo_uuid, algorithm.problem, algorithm.version, hash_value),
    )
    cursor.connection.commit()
    return algo_uuid


def register_module(module: Module, hash_value: str) -> str | None:
    if module_hash_exists(hash_value):
        return None
    tags = json.dumps(module.tags)
    module_uuid = str(uuid.uuid4())
    cursor.execute(
        "INSERT INTO modules (uuid, name, version, hash, tags) VALUES (?, ?, ?, ?, ?)",
        (module_uuid, module.name, module.version, hash_value, tags),
    )
    cursor.connection.commit()
    return module_uuid


def clear_algorithm():
    cursor.execute("DELETE FROM algorithms")
    cursor.connection.commit()


def clear_module():
    cursor.execute("DELETE FROM modules")
    cursor.connection.commit()


def delete_module(module_uuid: str) -> bool:
    matches = get_module(module_uuid)
    if len(matches) == 0:
        raise LookupError(f"No module found matching UUID '{module_uuid}'.")
    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous UUID '{module_uuid}': {len(matches)} modules match this prefix."
        )

    full_uuid = matches[0][0]
    cursor.execute("DELETE FROM modules WHERE uuid = ?", (full_uuid,))
    cursor.connection.commit()
    return cursor.rowcount > 0


def delete_algorithm(algo_uuid: str) -> bool:
    matches = get_algorithm(algo_uuid)
    if len(matches) == 0:
        raise LookupError(f"No algorithm found matching UUID '{algo_uuid}'.")
    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous UUID '{algo_uuid}': {len(matches)} algorithms match this prefix."
        )

    full_uuid = matches[0][0]
    cursor.execute("DELETE FROM algorithms WHERE uuid = ?", (full_uuid,))
    cursor.connection.commit()
    return cursor.rowcount > 0


def get_algorithm(algo_uuid: str) -> list[tuple]:
    cursor.execute(
        "SELECT uuid, problem, version, hash FROM algorithms WHERE uuid LIKE ?",
        (f"{algo_uuid}%",),
    )
    return cursor.fetchall()


def get_algorithms() -> list[tuple]:
    cursor.execute("SELECT uuid, problem, version, hash FROM algorithms")
    return cursor.fetchall()


def get_modules() -> list[tuple]:
    cursor.execute("SELECT uuid, name, version, hash, tags FROM modules")
    return cursor.fetchall()


def get_module(module_uuid: str) -> list[tuple] | None:
    cursor.execute(
        "SELECT uuid, name, version, hash, tags FROM modules WHERE uuid LIKE ?",
        (f"{module_uuid}%",),
    )
    return cursor.fetchall()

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
