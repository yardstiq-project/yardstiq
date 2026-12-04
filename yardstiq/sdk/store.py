from yardstiq.database import list_modules
from yardstiq.object import Module


class _StoreMeta(type):
    def __getitem__(cls, data: str | tuple[str, str | int]) -> Module:
        modules = list_modules()

        if isinstance(data, str):
            candidates = modules.get(data)
            if not candidates:
                raise KeyError(f"Can't find module '{data}' in store.")
            if len(candidates) > 1:
                versions = ", ".join(str(m.version) for m in candidates)
                raise KeyError(
                    f"Multiple versions found for '{data}' ({versions}). "
                    f"Specify a version or index: Store['{data}', <version|index>]."
                )
            return candidates[0]

        if isinstance(data, tuple) and len(data) == 2:
            name, selector = data
            candidates = modules.get(name)
            if not candidates:
                raise KeyError(f"Can't find module '{name}' in store.")

            if isinstance(selector, int):
                try:
                    return candidates[selector]
                except IndexError as e:
                    raise KeyError(f"Index {selector} out of bounds for '{name}'.") from e

            if isinstance(selector, str):
                for module in candidates:
                    if module.version == selector:
                        return module
                raise KeyError(f"Missing module '{name}' with version '{selector}'.")

        raise KeyError(f"Unsupported usage of the store: {data!r}")

    def __getattr__(cls, name: str) -> Module:
        try:
            return cls[name]
        except KeyError as e:
            raise AttributeError(e.args[0]) from e


class Store(metaclass=_StoreMeta):
    def __new__(cls, *args, **kwargs):
        raise TypeError("Store cannot be instantiated.")