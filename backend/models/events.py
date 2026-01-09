from dataclasses import dataclass
from typing import Optional, Dict, Any

@dataclass(order=True)
class Event:
    time: int
    node_id: int
    event_type: str
    data: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.data is None:
            self.data = {}
