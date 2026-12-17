from websocket import Any
from dataclasses import dataclass

@dataclass(frozen=True)
class PricingInfo:
    currency : str
    content : dict[str, Any]

@dataclass(frozen=True)
class ResourceSpecs:
    model_name : str
    type : str
    qubits_count : int
    modality : str
    technology : str
    topology : str
    shot_limit : int
    ops_limit : int
    mcm : bool
    reset : bool
    bookable : bool
    gateset : list[str]

@dataclass(frozen=True)
class ResourceMeta:
    name : str
    id : str
    provider : str
    availability : str
    description : str
    region : str

@dataclass(frozen=True)
class ResourceInfo:
    info : ResourceMeta
    pricing : PricingInfo
    qpu_specs : ResourceSpecs
