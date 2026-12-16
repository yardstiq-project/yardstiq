from abc import ABCMeta

class EngineMeta(ABCMeta):
    def __and__(cls, other) -> bool:
        if getattr(other, "type", None) is None:
            raise TypeError("Error: No type found for other engine")
        return cls.type == other.type