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

            if not isinstance(selector, bool) and isinstance(selector, int):
                try:
                    return candidates[selector]
                except IndexError as e:
                    raise KeyError(
                        f"Index {selector} out of bounds for '{name}'."
                    ) from e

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

    @classmethod
    def list(
        cls,
        name: str | None = None,
        version: str | None = None,
        tags: list[str] | None = None,
    ) -> list[Module]:
        """"""
        modules_by_name = list_modules()

        if name is not None:
            candidates = modules_by_name.get(name, [])
        else:
            candidates = [
                module
                for module_list in modules_by_name.values()
                for module in module_list
            ]

        if version is not None:
            candidates = [m for m in candidates if m.version == version]

        if tags is not None:
            required_tags = set(tags)
            candidates = [m for m in candidates if required_tags.issubset(set(m.tags))]

        return candidates
