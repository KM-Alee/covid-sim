import random
import math
from typing import Dict, List, Tuple, Set
from ..models.node import Node, NodeType, NodeState
from ..data_structures.disjoint_set import DisjointSet

class WorldGenerator:
    """
    Generates realistic organic world layouts using:
    - Districts/Neighborhoods for city structure
    - Poisson Disc Sampling for natural spacing
    - Organic clustering for households within districts
    - Natural hub placement (not grid-based)
    """
    
    def __init__(self, population: int = 3000, world_size: float = 4.0, num_districts: int = 6):
        self.population = population
        self.world_size = world_size
        self.num_districts = num_districts
        self.household_sizes = [1, 2, 2, 3, 3, 3, 4, 4, 5]
    
    def _poisson_disc_sampling(self, radius: float, k: int = 30) -> List[Tuple[float, float]]:
        """
        Poisson Disc Sampling for natural, evenly-spaced point distribution.
        Creates realistic city layout without grid artifacts.
        """
        cell_size = radius / math.sqrt(2)
        grid_width = int(math.ceil(self.world_size / cell_size))
        grid: Dict[Tuple[int, int], Tuple[float, float]] = {}
        
        def get_cell(point):
            return (int(point[0] / cell_size), int(point[1] / cell_size))
        
        def in_neighborhood(point, radius_sq):
            cell = get_cell(point)
            for i in range(-2, 3):
                for j in range(-2, 3):
                    neighbor_cell = (cell[0] + i, cell[1] + j)
                    if neighbor_cell in grid:
                        neighbor = grid[neighbor_cell]
                        dx = point[0] - neighbor[0]
                        dy = point[1] - neighbor[1]
                        if dx * dx + dy * dy < radius_sq:
                            return True
            return False
        
        points = []
        active = []
        
        first_point = (random.uniform(0, self.world_size), random.uniform(0, self.world_size))
        points.append(first_point)
        active.append(first_point)
        grid[get_cell(first_point)] = first_point
        
        radius_sq = radius * radius
        
        while active and len(points) < self.population // 2:
            idx = random.randint(0, len(active) - 1)
            center = active[idx]
            found = False
            
            for _ in range(k):
                angle = random.uniform(0, 2 * math.pi)
                r = random.uniform(radius, 2 * radius)
                new_point = (
                    center[0] + r * math.cos(angle),
                    center[1] + r * math.sin(angle)
                )
                
                if (0 <= new_point[0] < self.world_size and 
                    0 <= new_point[1] < self.world_size and
                    not in_neighborhood(new_point, radius_sq)):
                    points.append(new_point)
                    active.append(new_point)
                    grid[get_cell(new_point)] = new_point
                    found = True
                    break
            
            if not found:
                active[idx] = active[-1]
                active.pop()
        
        return points
    
    def _create_districts(self) -> List[Dict]:
        """Create district centers using golden spiral for natural spacing"""
        districts = []
        center = self.world_size / 2
        golden_angle = math.pi * (3 - math.sqrt(5))
        
        for i in range(self.num_districts):
            angle = i * golden_angle
            radius = (self.world_size * 0.35) * math.sqrt(i / max(1, self.num_districts - 1))
            
            district_center_x = center + radius * math.cos(angle)
            district_center_y = center + radius * math.sin(angle)
            
            districts.append({
                'id': i,
                'center_x': district_center_x,
                'center_y': district_center_y,
                'radius': self.world_size / (2.5 * math.sqrt(self.num_districts))
            })
        
        return districts
    
    def _create_households(self, points: List[Tuple[float, float]], districts: List[Dict]) -> Tuple[Dict[int, List[int]], Dict[int, int], Dict[int, int]]:
        """Create household clusters using organic grouping within districts"""
        households: Dict[int, List[int]] = {}
        node_to_household: Dict[int, int] = {}
        node_to_district: Dict[int, int] = {}
        
        node_id = 0
        household_id = 0
        
        for point in points:
            if node_id >= self.population:
                break
            
            district_id = 0
            min_dist = float('inf')
            for district in districts:
                dx = point[0] - district['center_x']
                dy = point[1] - district['center_y']
                dist = math.sqrt(dx * dx + dy * dy)
                if dist < min_dist:
                    min_dist = dist
                    district_id = district['id']
            
            household_size = min(random.choice(self.household_sizes), self.population - node_id)
            household_members = []
            
            for i in range(household_size):
                angle = random.uniform(0, 2 * math.pi)
                offset = random.uniform(0, 0.01)
                member_pos = (
                    point[0] + offset * math.cos(angle),
                    point[1] + offset * math.sin(angle)
                )
                household_members.append(node_id)
                node_to_household[node_id] = household_id
                node_to_district[node_id] = district_id
                node_id += 1
            
            households[household_id] = household_members
            household_id += 1
        
        return households, node_to_household, node_to_district
    
    def _place_hubs(self, existing_points: List[Tuple[float, float]], 
                    num_markets: int, num_schools: int, num_hospitals: int) -> Dict[int, Tuple[float, float, NodeType]]:
        """Place social hubs in natural locations"""
        hubs = {}
        node_id = self.population
        
        center = self.world_size / 2
        
        if num_hospitals > 0:
            hubs[node_id] = (center, center, NodeType.HOSPITAL)
            node_id += 1
        
        golden_angle = math.pi * (3 - math.sqrt(5))
        
        for i in range(num_schools):
            angle = i * golden_angle
            radius = 0.8 + random.uniform(-0.2, 0.2)
            x = center + radius * math.cos(angle)
            y = center + radius * math.sin(angle)
            hubs[node_id] = (x, y, NodeType.SCHOOL)
            node_id += 1
        
        for i in range(num_markets):
            angle = i * golden_angle + math.pi / 3
            radius = 1.2 + random.uniform(-0.2, 0.2)
            x = center + radius * math.cos(angle)
            y = center + radius * math.sin(angle)
            hubs[node_id] = (x, y, NodeType.MARKET)
            node_id += 1
        
        return hubs
    
    def _create_social_network(self, households: Dict[int, List[int]], 
                               node_to_household: Dict[int, int],
                               k_neighbors: int, rewire_prob: float) -> Dict[int, Set[int]]:
        """Create small-world social network using Watts-Strogatz inspired approach"""
        adjacency: Dict[int, Set[int]] = {i: set() for i in range(self.population)}
        
        for household_members in households.values():
            for i, node1 in enumerate(household_members):
                for node2 in household_members[i + 1:]:
                    adjacency[node1].add(node2)
                    adjacency[node2].add(node1)
        
        household_list = list(households.keys())
        num_households = len(household_list)
        
        for i, hid in enumerate(household_list):
            for offset in range(1, min(k_neighbors // 2 + 1, num_households // 2)):
                neighbor_hid = household_list[(i + offset) % num_households]
                
                if random.random() < rewire_prob:
                    neighbor_hid = random.choice(household_list)
                
                if neighbor_hid != hid:
                    node1 = random.choice(households[hid])
                    node2 = random.choice(households[neighbor_hid])
                    adjacency[node1].add(node2)
                    adjacency[node2].add(node1)
        
        extra_edges = int(self.population * 0.3)
        for _ in range(extra_edges):
            node1 = random.randint(0, self.population - 1)
            node2 = random.randint(0, self.population - 1)
            if (node1 != node2 and 
                node_to_household.get(node1) != node_to_household.get(node2)):
                adjacency[node1].add(node2)
                adjacency[node2].add(node1)
        
        return adjacency
    
    def generate(self, k_neighbors: int = 4, rewire_prob: float = 0.1,
                 num_markets: int = 2, num_schools: int = 1, num_hospitals: int = 1) -> Tuple[List[Node], Dict[int, Set[int]]]:
        """Generate complete world with organic layout"""
        
        districts = self._create_districts()
        
        min_distance = 0.08
        points = self._poisson_disc_sampling(min_distance)
        
        households, node_to_household, node_to_district = self._create_households(points, districts)
        
        nodes = []
        point_idx = 0
        household_home_positions: Dict[int, Tuple[float, float]] = {}
        
        for node_id in range(self.population):
            household_id = node_to_household[node_id]
            household_members = households[household_id]
            base_idx = household_members.index(node_id)
            district_id = node_to_district[node_id]
            
            if household_id not in household_home_positions:
                if point_idx < len(points):
                    base_point = points[point_idx]
                    point_idx += 1
                else:
                    district = districts[district_id % len(districts)]
                    angle = random.uniform(0, 2 * math.pi)
                    radius = random.uniform(0, district['radius'])
                    base_point = (
                        district['center_x'] + radius * math.cos(angle),
                        district['center_y'] + radius * math.sin(angle)
                    )
                household_home_positions[household_id] = base_point
            else:
                base_point = household_home_positions[household_id]
            
            angle = random.uniform(0, 2 * math.pi)
            offset = random.uniform(0, 0.02) * base_idx
            x = base_point[0] + offset * math.cos(angle)
            y = base_point[1] + offset * math.sin(angle)
            
            x = max(0, min(self.world_size, x))
            y = max(0, min(self.world_size, y))
            
            is_student = random.random() < 0.2
            schedule_start = 8 if is_student else random.randint(7, 9)
            schedule_end = 15 if is_student else schedule_start + 8
            
            node = Node(
                id=node_id,
                x=x,
                y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.PERSON,
                household_id=household_id,
                district_id=district_id,
                home_x=x,
                home_y=y,
                infectivity_multiplier=random.uniform(0.8, 1.2),
                schedule_start=schedule_start,
                schedule_end=schedule_end
            )
            nodes.append(node)
        
        super_spreaders = random.sample(range(self.population), int(self.population * 0.05))
        for node_id in super_spreaders:
            nodes[node_id].infectivity_multiplier = 5.0
        
        hubs = self._place_hubs(points, num_markets, num_schools, num_hospitals)
        for hub_id, (x, y, hub_type) in hubs.items():
            node = Node(
                id=hub_id,
                x=x,
                y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=hub_type,
                household_id=-1,
                district_id=-1,
                home_x=x,
                home_y=y,
                infectivity_multiplier=2.0
            )
            nodes.append(node)
        
        adjacency = self._create_social_network(households, node_to_household, k_neighbors, rewire_prob)
        
        markets = [n.id for n in nodes if n.node_type == NodeType.MARKET]
        schools = [n.id for n in nodes if n.node_type == NodeType.SCHOOL]
        hospitals = [n.id for n in nodes if n.node_type == NodeType.HOSPITAL]
        
        for node in nodes[:self.population]:
            if schools and node.schedule_start == 8:
                school = random.choice(schools)
                adjacency[node.id].add(school)
                if school not in adjacency:
                    adjacency[school] = set()
                adjacency[school].add(node.id)
                node.hub_id = school
            elif markets and random.random() < 0.6:
                market = random.choice(markets)
                adjacency[node.id].add(market)
                if market not in adjacency:
                    adjacency[market] = set()
                adjacency[market].add(node.id)
                node.hub_id = market
            
            if hospitals and random.random() < 0.1:
                hospital = random.choice(hospitals)
                adjacency[node.id].add(hospital)
                if hospital not in adjacency:
                    adjacency[hospital] = set()
                adjacency[hospital].add(node.id)
        
        return nodes, adjacency
