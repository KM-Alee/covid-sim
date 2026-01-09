from typing import Dict, List, Set, Tuple
from collections import defaultdict
import random
import math
import logging
import time

from ..models.node import Node, NodeState, NodeType, PersonType
from ..models.events import Event
from ..data_structures.spatial_hash import SpatialHashGrid
from ..data_structures.event_queue import OptimizedEventQueue
from ..services.city_gen import CityGenerator
from ..services.road_network import RoadNetwork
from ..services.disease_spread import DiseaseSpreadEngine
from ..services.interventions import InterventionManager
from .config import SimulationConfig

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')

class Simulation:
    """
    Main simulation engine with advanced DSA implementations.
    - Spatial hashing for O(1) neighbor queries
    - Priority queue for O(log n) event scheduling
    - Disjoint set for community detection
    - Optimized batch updates
    """
    
    def __init__(self, config: SimulationConfig):
        logger.info("📊 Simulation.__init__ called")
        t_start = time.time()
        
        self.config = config
        self.current_day = 0
        self.current_hour = 0
        self.step_count = 0
        
        t0 = time.time()
        city_gen = CityGenerator(
            population=config.population,
            world_size=config.world_size,
            num_districts=config.num_districts
        )
        logger.info(f"CityGenerator created in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        node_list, self.adjacency, road_nodes, road_edges = city_gen.generate(
            k_neighbors=config.k_neighbors,
            rewire_prob=config.rewire_prob
        )
        logger.info(f"City generation complete in {time.time()-t0:.2f}s")
        
        self.nodes: Dict[int, Node] = {node.id: node for node in node_list}
        
        self.road_network = city_gen.road_network
        self.road_nodes = road_nodes
        self.road_edges = road_edges
        
        self.spatial_grid = SpatialHashGrid(cell_size=0.15)
        for node in self.nodes.values():
            self.spatial_grid.insert(node.id, node.x, node.y)
        
        self.event_queue = OptimizedEventQueue()
        
        self.disease_engine = DiseaseSpreadEngine(
            base_beta=config.infection_prob,
            mean_incubation=config.incubation_period,
            mean_recovery=config.recovery_period
        )
        
        self.intervention_manager = InterventionManager(
            waning_immunity_days=config.waning_immunity_days
        )
        
        person_ids = [n.id for n in self.nodes.values() if n.node_type == NodeType.PERSON]
        self.state_sets: Dict[NodeState, Set[int]] = {
            NodeState.SUSCEPTIBLE: set(person_ids),
            NodeState.EXPOSED: set(),
            NodeState.INFECTIOUS: set(),
            NodeState.RECOVERED: set()
        }
        
        self.history = {
            'day': [],
            'susceptible': [],
            'exposed': [],
            'infectious': [],
            'recovered': [],
            'quarantined': []
        }
        
        person_nodes = [n for n in self.nodes.values() if n.node_type == NodeType.PERSON]
        if person_nodes:
            patient_zero = random.choice(person_nodes)
            self._change_state(patient_zero, NodeState.INFECTIOUS)
            recovery_time = self.current_day + self.disease_engine._get_recovery_time()
            self.event_queue.push(Event(recovery_time, patient_zero.id, 'recover'))
        
        self._record_history()
    
    def _change_state(self, node: Node, new_state: NodeState):
        """Change node state with set tracking - O(1)"""
        old_state = node.state
        if old_state != new_state:
            self.state_sets[old_state].discard(node.id)
            self.state_sets[new_state].add(node.id)
            node.state = new_state
    
    def _spatial_infection_spread(self, infectious_nodes: List[Node]):
        """Spread infection based on spatial proximity"""
        infection_radius = 0.05
        spatial_infection_prob = self.disease_engine.current_beta * 0.15
        
        for infectious_node in infectious_nodes:
            if infectious_node.node_type != NodeType.PERSON:
                continue
            
            if infectious_node.is_quarantined:
                continue
            
            nearby_ids = self.spatial_grid.query_radius(
                infectious_node.x, infectious_node.y,
                infection_radius
            )
            
            for nearby_id in nearby_ids:
                if nearby_id == infectious_node.id:
                    continue
                
                if nearby_id not in self.nodes:
                    continue
                
                nearby_node = self.nodes[nearby_id]
                
                if nearby_node.node_type != NodeType.PERSON:
                    continue
                
                if nearby_node.state != NodeState.SUSCEPTIBLE:
                    continue
                
                dist_sq = (infectious_node.x - nearby_node.x) ** 2 + (infectious_node.y - nearby_node.y) ** 2
                if dist_sq >= infection_radius ** 2:
                    continue
                
                effective_prob = spatial_infection_prob * infectious_node.infectivity_multiplier
                
                if random.random() < effective_prob:
                    self._change_state(nearby_node, NodeState.EXPOSED)
                    incubation_time = self.current_day + self.disease_engine._get_incubation_time()
                    event = Event(
                        time=incubation_time,
                        node_id=nearby_node.id,
                        event_type='become_infectious'
                    )
                    self.event_queue.push(event)
    
    def _record_history(self):
        """Record current statistics"""
        self.history['day'].append(self.current_day)
        self.history['susceptible'].append(len(self.state_sets[NodeState.SUSCEPTIBLE]))
        self.history['exposed'].append(len(self.state_sets[NodeState.EXPOSED]))
        self.history['infectious'].append(len(self.state_sets[NodeState.INFECTIOUS]))
        self.history['recovered'].append(len(self.state_sets[NodeState.RECOVERED]))
        
        quarantined_count = sum(1 for n in self.nodes.values() if n.is_quarantined)
        self.history['quarantined'].append(quarantined_count)
    
    def _determine_target_location(self, node: Node, hour: int) -> Tuple[float, float]:
        if node.is_quarantined or self.disease_engine.social_distancing_active:
            return node.home_x, node.home_y
        
        is_working_hours = node.schedule_start <= hour < node.schedule_end
        
        if is_working_hours:
            is_lunch_time = 12 <= hour < 13
            if is_lunch_time and random.random() < 0.25:
                restaurants = [n for n in self.nodes.values() if n.node_type == NodeType.RESTAURANT]
                if restaurants:
                    restaurant = random.choice(restaurants)
                    return restaurant.x, restaurant.y
            
            if node.work_id and node.work_id in self.nodes:
                work_building = self.nodes[node.work_id]
                return work_building.x, work_building.y
            elif node.hub_id and node.hub_id in self.nodes:
                hub = self.nodes[node.hub_id]
                return hub.x, hub.y
        
        elif 17 <= hour < 21:
            if node.favorite_places and random.random() < 0.35:
                fav_place = random.choice(node.favorite_places)
                if fav_place in self.nodes:
                    place = self.nodes[fav_place]
                    return place.x, place.y
            
            if random.random() < 0.2:
                restaurants = [n for n in self.nodes.values() if n.node_type == NodeType.RESTAURANT]
                if restaurants:
                    restaurant = random.choice(restaurants)
                    return restaurant.x, restaurant.y
        
        elif 7 <= hour < 8 and random.random() < 0.15:
            shops = [n for n in self.nodes.values() if n.node_type == NodeType.SHOP]
            if shops:
                shop = random.choice(shops)
                return shop.x, shop.y
        
        return node.home_x, node.home_y
    
    def _update_positions(self):
        """Update node positions using pathfinding along roads (optimized batch processing)"""
        hour = self.current_hour
        base_speed = 0.12 * self.config.speed_multiplier
        
        person_nodes = [n for n in self.nodes.values() if n.node_type == NodeType.PERSON]
        
        spatial_updates = []
        
        for node in person_nodes:
            target_x, target_y = self._determine_target_location(node, hour)
            
            current_dist_sq = (node.x - target_x) ** 2 + (node.y - target_y) ** 2
            
            if current_dist_sq < 0.0025:
                if len(node.path) > 0:
                    node.path = []
                    node.current_path_index = 0
                continue
            
            if len(node.path) == 0 or node.current_path_index >= len(node.path):
                start_road = self.road_network.get_nearest_road_node(node.x, node.y)
                end_road = self.road_network.get_nearest_road_node(target_x, target_y)
                
                if start_road != end_road:
                    path = self.road_network.find_path(start_road, end_road)
                    if path:
                        node.path = path
                        node.current_path_index = 0
            
            if len(node.path) > 0 and node.current_path_index < len(node.path):
                road_node_id = node.path[node.current_path_index]
                road_x, road_y = self.road_nodes[road_node_id]
                
                dx = road_x - node.x
                dy = road_y - node.y
                dist_sq = dx * dx + dy * dy
                
                if dist_sq < 0.0009:
                    node.current_path_index += 1
                    if node.current_path_index >= len(node.path):
                        node.x = target_x
                        node.y = target_y
                        spatial_updates.append(node.id)
                else:
                    dist = math.sqrt(dist_sq)
                    ratio = min(base_speed / dist, 1.0)
                    node.x += dx * ratio
                    node.y += dy * ratio
                    spatial_updates.append(node.id)
            else:
                dx = target_x - node.x
                dy = target_y - node.y
                dist_sq = dx * dx + dy * dy
                
                if dist_sq > base_speed * base_speed:
                    dist = math.sqrt(dist_sq)
                    ratio = base_speed / dist
                    node.x += dx * ratio
                    node.y += dy * ratio
                    spatial_updates.append(node.id)
                else:
                    node.x = target_x
                    node.y = target_y
                    spatial_updates.append(node.id)
        
        for node_id in spatial_updates:
            node = self.nodes[node_id]
            self.spatial_grid.update(node_id, node.x, node.y)
    
    def step(self) -> bool:
        """
        Execute one simulation step (1 hour).
        Returns True if simulation should continue.
        """
        self.current_hour += 1
        is_new_day = False
        
        if self.current_hour >= 24:
            self.current_hour = 0
            self.current_day += 1
            is_new_day = True
        
        infectious_count = len(self.state_sets[NodeState.INFECTIOUS])
        self.disease_engine.update_social_distancing(
            infectious_count,
            self.config.population
        )
        
        if is_new_day:
            while self.event_queue and self.event_queue.peek_time() <= self.current_day:
                event = self.event_queue.pop()
                
                if event.node_id not in self.nodes:
                    continue
                
                node = self.nodes[event.node_id]
                
                if event.event_type == 'become_infectious':
                    if node.state == NodeState.EXPOSED:
                        self._change_state(node, NodeState.INFECTIOUS)
                        recovery_time = self.current_day + self.disease_engine._get_recovery_time()
                        self.event_queue.push(Event(recovery_time, node.id, 'recover'))
                
                elif event.event_type == 'recover':
                    if node.state == NodeState.INFECTIOUS:
                        self._change_state(node, NodeState.RECOVERED)
                        lose_immunity_time = self.current_day + self.intervention_manager.waning_immunity_days
                        self.event_queue.push(Event(lose_immunity_time, node.id, 'lose_immunity'))
                
                elif event.event_type == 'lose_immunity':
                    if node.state == NodeState.RECOVERED:
                        self._change_state(node, NodeState.SUSCEPTIBLE)
                
                elif event.event_type == 'end_quarantine':
                    self.intervention_manager.end_quarantine(node.id, self.nodes, self.adjacency)
        
        infectious_nodes = [self.nodes[nid] for nid in self.state_sets[NodeState.INFECTIOUS]]
        newly_infected = self.disease_engine.spread_from_infectious(
            infectious_nodes,
            self.nodes,
            self.adjacency,
            self.current_day,
            self.event_queue
        )
        
        for node_id in newly_infected:
            node = self.nodes[node_id]
            self._change_state(node, NodeState.EXPOSED)
        
        self._spatial_infection_spread(infectious_nodes)
        
        self._update_positions()
        
        if is_new_day:
            self._record_history()
        
        self.step_count += 1
        
        active_cases = len(self.state_sets[NodeState.INFECTIOUS]) + len(self.state_sets[NodeState.EXPOSED])
        susceptible_count = len(self.state_sets[NodeState.SUSCEPTIBLE])
        
        if active_cases == 0 and susceptible_count == 0:
            return False
        
        if self.current_day > 100:
            return False
        
        return active_cases > 0 or susceptible_count > 0
    
    def vaccinate(self, count: int) -> int:
        """Vaccinate population"""
        vaccinated_ids = self.intervention_manager.vaccinate_population(
            self.nodes,
            self.current_day,
            self.event_queue,
            count
        )
        
        for node_id in vaccinated_ids:
            node = self.nodes[node_id]
            self._change_state(node, NodeState.RECOVERED)
        
        return len(vaccinated_ids)
    
    def quarantine(self) -> int:
        """Quarantine all infectious individuals"""
        return self.intervention_manager.quarantine_infectious(
            self.nodes,
            self.adjacency,
            self.current_day,
            self.event_queue
        )
    
    def get_topology(self) -> Dict:
        """Get initial topology data including roads"""
        nodes_data = []
        for node in self.nodes.values():
            node_data = {
                'id': node.id,
                'x': node.x,
                'y': node.y,
                'type': int(node.node_type),
                'household': node.household_id,
                'district': node.district_id,
                'home_x': node.home_x,
                'home_y': node.home_y,
                'infectivity': round(node.infectivity_multiplier, 2)
            }
            
            if hasattr(node, 'person_type'):
                node_data['person_type'] = int(node.person_type)
            if hasattr(node, 'work_id'):
                node_data['work_id'] = node.work_id
            
            nodes_data.append(node_data)
        
        edges_data = []
        seen = set()
        for node_id, neighbors in self.adjacency.items():
            if node_id not in self.nodes:
                continue
            for neighbor_id in neighbors:
                if neighbor_id not in self.nodes:
                    continue
                edge = tuple(sorted([node_id, neighbor_id]))
                if edge not in seen:
                    edges_data.append({'from': edge[0], 'to': edge[1]})
                    seen.add(edge)
        
        road_nodes_data = []
        for road_id, (x, y) in self.road_nodes.items():
            road_nodes_data.append({
                'id': road_id,
                'x': x,
                'y': y
            })
        
        road_edges_data = []
        seen_roads = set()
        main_arteries = getattr(self.road_network, 'main_arteries', set())
        
        for road_id, neighbors in self.road_edges.items():
            for neighbor_id in neighbors:
                edge = tuple(sorted([road_id, neighbor_id]))
                if edge not in seen_roads:
                    is_main = edge in main_arteries
                    road_edges_data.append({
                        'from': edge[0], 
                        'to': edge[1],
                        'main': is_main
                    })
                    seen_roads.add(edge)
        
        return {
            'nodes': nodes_data,
            'edges': edges_data,
            'roads': {
                'nodes': road_nodes_data,
                'edges': road_edges_data
            }
        }
    
    def get_states(self) -> Dict[int, int]:
        """Get current node states (only for person nodes)"""
        return {node.id: int(node.state) for node in self.nodes.values() if node.node_type == NodeType.PERSON}
    
    def get_positions(self) -> Dict[int, Dict[str, float]]:
        """Get current node positions"""
        return {node.id: {'x': node.x, 'y': node.y} for node in self.nodes.values()}
    
    def get_quarantined(self) -> List[int]:
        """Get list of quarantined nodes"""
        return [node.id for node in self.nodes.values() if node.is_quarantined]
    
    def get_statistics(self) -> Dict:
        """Get current statistics"""
        avg_degree = sum(len(neighbors) for neighbors in self.adjacency.values()) / len(self.adjacency) if self.adjacency else 0
        
        return {
            'day': f"Day {self.current_day} - {self.current_hour:02d}:00",
            'susceptible': len(self.state_sets[NodeState.SUSCEPTIBLE]),
            'exposed': len(self.state_sets[NodeState.EXPOSED]),
            'infectious': len(self.state_sets[NodeState.INFECTIOUS]),
            'recovered': len(self.state_sets[NodeState.RECOVERED]),
            'total': self.config.population,
            'r0': round(self.disease_engine.calculate_r0(avg_degree), 2),
            'distancing': self.disease_engine.social_distancing_active,
            'quarantined': sum(1 for n in self.nodes.values() if n.is_quarantined)
        }
    
    def get_history(self) -> Dict:
        """Get historical data"""
        return self.history
