from enum import IntEnum
from dataclasses import dataclass, field
from typing import Optional, List

class NodeState(IntEnum):
    SUSCEPTIBLE = 0
    EXPOSED = 1
    INFECTIOUS = 2
    RECOVERED = 3

class NodeType(IntEnum):
    PERSON = 0
    MARKET = 1
    SCHOOL = 2
    HOSPITAL = 3
    OFFICE = 4
    PARK = 5
    RESTAURANT = 6
    SHOP = 7
    COMMUNITY_CENTER = 8
    HOME = 9
    ROAD_NODE = 10

class PersonType(IntEnum):
    WORKER = 0
    STUDENT = 1
    ELDERLY = 2
    CHILD = 3

class DistrictType(IntEnum):
    RESIDENTIAL = 0
    COMMERCIAL = 1
    INDUSTRIAL = 2
    MIXED = 3

@dataclass
class Node:
    id: int
    x: float
    y: float
    state: NodeState
    node_type: NodeType
    household_id: int = -1
    district_id: int = -1
    home_x: float = 0.0
    home_y: float = 0.0
    infectivity_multiplier: float = 1.0
    is_quarantined: bool = False
    schedule_start: int = 8
    schedule_end: int = 17
    hub_id: Optional[int] = None
    person_type: PersonType = PersonType.WORKER
    work_id: Optional[int] = None
    favorite_places: List[int] = field(default_factory=list)
    path: List[int] = field(default_factory=list)
    current_path_index: int = 0
    
    def __hash__(self):
        return self.id
    
    def __eq__(self, other):
        return isinstance(other, Node) and self.id == other.id
