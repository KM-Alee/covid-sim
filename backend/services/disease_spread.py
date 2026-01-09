import random
from typing import Dict, Set, List
from ..models.node import Node, NodeState
from ..models.events import Event
from ..data_structures.event_queue import OptimizedEventQueue

class DiseaseSpreadEngine:
    """
    Optimized disease spread engine using spatial awareness.
    Implements SEIR model with realistic transmission dynamics.
    """
    
    def __init__(self, base_beta: float, mean_incubation: int, mean_recovery: int):
        self.base_beta = base_beta
        self.current_beta = base_beta
        self.mean_incubation = mean_incubation
        self.mean_recovery = mean_recovery
        self.social_distancing_active = False
        self.lockdown_activate_threshold = 0.20
        self.lockdown_deactivate_threshold = 0.12
        self.social_distancing_factor = 0.5
    
    def _get_incubation_time(self) -> int:
        """Sample incubation period from gaussian distribution"""
        return max(1, int(random.gauss(self.mean_incubation, 1)))
    
    def _get_recovery_time(self) -> int:
        """Sample recovery period from gaussian distribution"""
        return max(1, int(random.gauss(self.mean_recovery, 2)))
    
    def update_social_distancing(self, infectious_count: int, total_population: int):
        """Update transmission rate based on infection levels with hysteresis"""
        infection_rate = infectious_count / total_population if total_population > 0 else 0
        
        if self.social_distancing_active:
            if infection_rate < self.lockdown_deactivate_threshold:
                self.social_distancing_active = False
                self.current_beta = self.base_beta * 0.85
            else:
                self.current_beta = self.base_beta * self.social_distancing_factor
        else:
            if infection_rate > self.lockdown_activate_threshold:
                self.social_distancing_active = True
                self.current_beta = self.base_beta * self.social_distancing_factor
            else:
                self.current_beta = self.base_beta * 0.85
    
    def attempt_infection(self, source: Node, target: Node, 
                         adjacency: Dict[int, Set[int]], current_day: int,
                         event_queue: OptimizedEventQueue) -> bool:
        """
        Attempt to infect target from source.
        Returns True if infection should occur (caller must update state).
        Uses optimized probability calculation.
        """
        if target.state != NodeState.SUSCEPTIBLE:
            return False
        
        if target.id not in adjacency.get(source.id, set()):
            return False
        
        if source.is_quarantined:
            if target.household_id != source.household_id:
                return False
        
        effective_beta = self.current_beta * source.infectivity_multiplier
        
        if random.random() < effective_beta:
            incubation_time = current_day + self._get_incubation_time()
            event = Event(
                time=incubation_time,
                node_id=target.id,
                event_type='become_infectious'
            )
            event_queue.push(event)
            return True
        
        return False
    
    def spread_from_infectious(self, infectious_nodes: List[Node], 
                              all_nodes: Dict[int, Node],
                              adjacency: Dict[int, Set[int]],
                              current_day: int,
                              event_queue: OptimizedEventQueue) -> List[int]:
        """
        Process disease spread from all infectious nodes.
        Returns list of newly infected node IDs (caller must update states).
        Optimized with early termination, batch processing, and pre-filtering.
        """
        newly_infected = []
        
        susceptible_ids = {n.id for n in all_nodes.values() if n.state == NodeState.SUSCEPTIBLE}
        
        if not susceptible_ids:
            return newly_infected
        
        for source in infectious_nodes:
            if source.id not in adjacency:
                continue
            
            neighbors = adjacency[source.id] & susceptible_ids
            
            if not neighbors:
                continue
            
            for neighbor_id in neighbors:
                target = all_nodes[neighbor_id]
                
                if self.attempt_infection(source, target, adjacency, current_day, event_queue):
                    newly_infected.append(neighbor_id)
                    susceptible_ids.discard(neighbor_id)
        
        return newly_infected
    
    def calculate_r0(self, avg_degree: float) -> float:
        """Calculate basic reproduction number"""
        return self.current_beta * 3.0 * self.mean_recovery * avg_degree
