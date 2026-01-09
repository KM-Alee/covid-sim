import random
from typing import Dict, Set, List
from ..models.node import Node, NodeState
from ..models.events import Event
from ..data_structures.event_queue import OptimizedEventQueue

class InterventionManager:
    """
    Manages public health interventions: quarantine, vaccination.
    Uses efficient set operations for fast lookups.
    """
    
    def __init__(self, waning_immunity_days: int = 90):
        self.waning_immunity_days = waning_immunity_days
        self.quarantined_edges: Dict[int, Set[int]] = {}
    
    def quarantine_infectious(self, nodes: Dict[int, Node],
                             adjacency: Dict[int, Set[int]],
                             current_day: int,
                             event_queue: OptimizedEventQueue,
                             duration_days: int = 14) -> int:
        """
        Quarantine all infectious individuals.
        Isolates from community but maintains household connections.
        Returns number of people quarantined.
        """
        count = 0
        
        for node in nodes.values():
            if node.state == NodeState.INFECTIOUS and not node.is_quarantined:
                node.is_quarantined = True
                
                if node.id in adjacency:
                    external_neighbors = set()
                    
                    for neighbor_id in adjacency[node.id]:
                        if neighbor_id in nodes:
                            neighbor = nodes[neighbor_id]
                            if neighbor.household_id != node.household_id:
                                external_neighbors.add(neighbor_id)
                    
                    if external_neighbors:
                        self.quarantined_edges[node.id] = external_neighbors
                        
                        for neighbor_id in external_neighbors:
                            adjacency[neighbor_id].discard(node.id)
                        
                        adjacency[node.id] -= external_neighbors
                
                event = Event(
                    time=current_day + duration_days,
                    node_id=node.id,
                    event_type='end_quarantine'
                )
                event_queue.push(event)
                count += 1
        
        return count
    
    def end_quarantine(self, node_id: int, nodes: Dict[int, Node],
                      adjacency: Dict[int, Set[int]]):
        """End quarantine for a specific node and restore connections"""
        if node_id not in nodes:
            return
        
        node = nodes[node_id]
        if node.is_quarantined:
            node.is_quarantined = False
            
            if node_id in self.quarantined_edges:
                restored_neighbors = self.quarantined_edges[node_id]
                
                adjacency[node_id].update(restored_neighbors)
                
                for neighbor_id in restored_neighbors:
                    if neighbor_id in adjacency:
                        adjacency[neighbor_id].add(node_id)
                
                del self.quarantined_edges[node_id]
    
    def vaccinate_population(self, nodes: Dict[int, Node],
                           current_day: int,
                           event_queue: OptimizedEventQueue,
                           count: int) -> List[int]:
        """
        Vaccinate susceptible individuals.
        Returns list of vaccinated node IDs (caller must update states).
        """
        susceptible = [n for n in nodes.values() 
                      if n.state == NodeState.SUSCEPTIBLE]
        
        targets = random.sample(susceptible, min(len(susceptible), count))
        
        vaccinated_ids = []
        for node in targets:
            event = Event(
                time=current_day + self.waning_immunity_days,
                node_id=node.id,
                event_type='lose_immunity'
            )
            event_queue.push(event)
            vaccinated_ids.append(node.id)
        
        return vaccinated_ids
