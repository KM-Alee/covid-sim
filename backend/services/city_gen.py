import random
import math
import logging
import time
from typing import Dict, List, Tuple, Set
from ..models.node import Node, NodeType, NodeState, PersonType, DistrictType
from .road_network import RoadNetwork

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')

class CityGenerator:
    
    def __init__(self, population: int = 3000, world_size: float = 6.0, num_districts: int = 8):
        logger.info(f"Initializing CityGenerator: pop={population}, size={world_size}")
        t0 = time.time()
        
        self.population = population
        self.world_size = world_size
        self.num_districts = num_districts
        self.household_sizes = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 5]
        
        self.road_network = RoadNetwork(world_size, grid_spacing=0.4)
        self.road_nodes, self.road_edges = self.road_network.generate_road_grid()
        logger.info(f"Road network generated: {len(self.road_nodes)} nodes, {sum(len(v) for v in self.road_edges.values())//2} edges in {time.time()-t0:.2f}s")
        
        self.next_node_id = len(self.road_nodes)
        
        self.buildings: Dict[int, Node] = {}
        self.homes: Dict[int, List[int]] = {}
        self.occupied_positions: List[Tuple[float, float]] = []
        self.road_positions_list = list(self.road_nodes.values())
        self.position_grid: Dict[Tuple[int, int], List[Tuple[float, float]]] = {}
        
    def _create_districts(self) -> List[Dict]:
        districts = []
        center = self.world_size / 2
        
        districts.append({
            'id': 0,
            'center_x': center,
            'center_y': center,
            'radius': self.world_size * 0.2,
            'type': DistrictType.COMMERCIAL,
            'name': 'Downtown/CBD'
        })
        
        num_rings = 2
        districts_per_ring = [6, 8]
        ring_radii = [self.world_size * 0.35, self.world_size * 0.52]
        
        ring_district_types = [
            [DistrictType.MIXED, DistrictType.COMMERCIAL, DistrictType.MIXED, 
             DistrictType.INDUSTRIAL, DistrictType.MIXED, DistrictType.COMMERCIAL],
            [DistrictType.RESIDENTIAL, DistrictType.RESIDENTIAL, DistrictType.MIXED,
             DistrictType.RESIDENTIAL, DistrictType.RESIDENTIAL, DistrictType.MIXED,
             DistrictType.RESIDENTIAL, DistrictType.RESIDENTIAL]
        ]
        
        district_id = 1
        for ring in range(num_rings):
            num_in_ring = districts_per_ring[ring]
            radius = ring_radii[ring]
            
            for i in range(num_in_ring):
                angle = (i / num_in_ring) * 2 * math.pi
                offset_angle = random.uniform(-0.15, 0.15)
                angle += offset_angle
                
                district_center_x = center + radius * math.cos(angle)
                district_center_y = center + radius * math.sin(angle)
                
                district_radius = self.world_size * (0.18 if ring == 0 else 0.22)
                
                districts.append({
                    'id': district_id,
                    'center_x': district_center_x,
                    'center_y': district_center_y,
                    'radius': district_radius,
                    'type': ring_district_types[ring][i % len(ring_district_types[ring])],
                    'name': f'District {district_id}'
                })
                district_id += 1
        
        return districts
    
    def _is_position_occupied(self, x: float, y: float, min_distance: float = 0.08) -> bool:
        """Check if position is too close to existing buildings using spatial grid"""
        cell_size = 0.2
        min_dist_sq = min_distance ** 2
        
        cx = int(x / cell_size)
        cy = int(y / cell_size)
        
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                cell_key = (cx + dx, cy + dy)
                if cell_key in self.position_grid:
                    for ox, oy in self.position_grid[cell_key]:
                        dist_sq = (x - ox) ** 2 + (y - oy) ** 2
                        if dist_sq < min_dist_sq:
                            return True
        return False
    
    def _add_occupied_position(self, x: float, y: float):
        """Add position to occupied list and spatial grid"""
        cell_size = 0.2
        cx = int(x / cell_size)
        cy = int(y / cell_size)
        cell_key = (cx, cy)
        
        if cell_key not in self.position_grid:
            self.position_grid[cell_key] = []
        self.position_grid[cell_key].append((x, y))
        self.occupied_positions.append((x, y))
    
    def _place_building_near_road(self, district: Dict, building_type: NodeType, 
                                   offset_from_road: float = 0.05) -> Tuple[float, float, int]:
        max_attempts = 80
        
        center = self.world_size / 2
        dist_from_center = math.sqrt((district['center_x'] - center) ** 2 + (district['center_y'] - center) ** 2)
        
        if building_type == NodeType.HOME:
            min_distance = 0.11
        elif building_type in [NodeType.OFFICE, NodeType.HOSPITAL]:
            min_distance = 0.16
        else:
            min_distance = 0.14
        
        for _ in range(max_attempts):
            angle = random.uniform(0, 2 * math.pi)
            
            if dist_from_center < self.world_size * 0.25:
                radius = random.uniform(0, district['radius'] * 0.6)
            else:
                radius = random.uniform(0, district['radius'] * 0.85)
            
            x = district['center_x'] + radius * math.cos(angle)
            y = district['center_y'] + radius * math.sin(angle)
            
            x = max(0.1, min(self.world_size - 0.1, x))
            y = max(0.1, min(self.world_size - 0.1, y))
            
            nearest_road = self.road_network.get_nearest_road_node(x, y)
            road_x, road_y = self.road_nodes[nearest_road]
            
            dx = x - road_x
            dy = y - road_y
            dist = math.sqrt(dx * dx + dy * dy)
            
            if dist < 0.005:
                perpendicular_angle = random.uniform(0, 2 * math.pi)
                final_x = road_x + offset_from_road * math.cos(perpendicular_angle)
                final_y = road_y + offset_from_road * math.sin(perpendicular_angle)
            elif dist > 0.01:
                ratio = offset_from_road / dist
                final_x = road_x + dx * ratio
                final_y = road_y + dy * ratio
            else:
                final_x = x + offset_from_road
                final_y = y
            
            final_x = max(0.05, min(self.world_size - 0.05, final_x))
            final_y = max(0.05, min(self.world_size - 0.05, final_y))
            
            if not self._is_position_occupied(final_x, final_y, min_distance):
                self._add_occupied_position(final_x, final_y)
                return final_x, final_y, nearest_road
        
        x = district['center_x']
        y = district['center_y']
        nearest_road = self.road_network.get_nearest_road_node(x, y)
        self._add_occupied_position(x, y)
        return x, y, nearest_road
    
    def _create_city_buildings(self, districts: List[Dict]) -> Dict[int, Node]:
        buildings = {}
        node_id = self.next_node_id
        center = self.world_size / 2
        
        downtown = [d for d in districts if d['type'] == DistrictType.COMMERCIAL and d['id'] == 0]
        commercial_districts = [d for d in districts if d['type'] in [DistrictType.COMMERCIAL, DistrictType.MIXED]]
        residential_districts = [d for d in districts if d['type'] in [DistrictType.RESIDENTIAL, DistrictType.MIXED]]
        
        num_hospitals = max(2, len(districts) // 5)
        num_schools = max(4, len(residential_districts))
        num_offices = max(12, self.population // 150)
        num_markets = max(6, len(districts) // 2)
        num_parks = max(5, len(districts) // 2)
        num_restaurants = max(10, self.population // 200)
        num_shops = max(14, self.population // 150)
        num_community_centers = max(3, len(residential_districts) // 2)
        
        for i in range(num_hospitals):
            if i == 0 and downtown:
                district = downtown[0]
            else:
                district = random.choice(commercial_districts)
            x, y, road_node = self._place_building_near_road(district, NodeType.HOSPITAL, offset_from_road=0.08)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.HOSPITAL,
                home_x=x, home_y=y,
                infectivity_multiplier=1.5
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_schools):
            district = random.choice(residential_districts)
            x, y, road_node = self._place_building_near_road(district, NodeType.SCHOOL)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.SCHOOL,
                home_x=x, home_y=y,
                infectivity_multiplier=2.0
            )
            buildings[node_id] = building
            node_id += 1
        
        downtown_offices = int(num_offices * 0.5)
        for i in range(num_offices):
            if i < downtown_offices and downtown:
                district = downtown[0]
                offset = random.uniform(0.04, 0.07)
            else:
                district = random.choice([d for d in districts if d['type'] in [DistrictType.COMMERCIAL, DistrictType.INDUSTRIAL, DistrictType.MIXED]])
                offset = random.uniform(0.05, 0.08)
            x, y, road_node = self._place_building_near_road(district, NodeType.OFFICE, offset_from_road=offset)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.OFFICE,
                home_x=x, home_y=y,
                infectivity_multiplier=1.8
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_markets):
            if i < 2 and downtown:
                district = downtown[0]
            else:
                district = random.choice([d for d in districts if d['type'] != DistrictType.INDUSTRIAL])
            x, y, road_node = self._place_building_near_road(district, NodeType.MARKET, offset_from_road=0.06)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.MARKET,
                home_x=x, home_y=y,
                infectivity_multiplier=2.5
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_parks):
            district = random.choice(districts)
            dist_from_center = math.sqrt((district['center_x'] - center) ** 2 + (district['center_y'] - center) ** 2)
            offset = 0.12 if dist_from_center > self.world_size * 0.3 else 0.09
            x, y, road_node = self._place_building_near_road(district, NodeType.PARK, offset_from_road=offset)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.PARK,
                home_x=x, home_y=y,
                infectivity_multiplier=0.5
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_restaurants):
            if i < num_restaurants // 3 and downtown:
                district = downtown[0]
            else:
                district = random.choice(commercial_districts)
            x, y, road_node = self._place_building_near_road(district, NodeType.RESTAURANT, offset_from_road=0.055)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.RESTAURANT,
                home_x=x, home_y=y,
                infectivity_multiplier=2.2
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_shops):
            if i < num_shops // 4 and downtown:
                district = downtown[0]
            else:
                district = random.choice([d for d in districts if d['type'] in [DistrictType.COMMERCIAL, DistrictType.MIXED, DistrictType.RESIDENTIAL]])
            x, y, road_node = self._place_building_near_road(district, NodeType.SHOP, offset_from_road=0.055)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.SHOP,
                home_x=x, home_y=y,
                infectivity_multiplier=1.6
            )
            buildings[node_id] = building
            node_id += 1
        
        for i in range(num_community_centers):
            district = random.choice(districts)
            x, y, road_node = self._place_building_near_road(district, NodeType.COMMUNITY_CENTER)
            
            building = Node(
                id=node_id,
                x=x, y=y,
                state=NodeState.SUSCEPTIBLE,
                node_type=NodeType.COMMUNITY_CENTER,
                home_x=x, home_y=y,
                infectivity_multiplier=1.7
            )
            buildings[node_id] = building
            node_id += 1
        
        self.next_node_id = node_id
        return buildings
    
    def _find_roads_in_district(self, district: Dict, road_positions: List[Tuple[float, float]]) -> List[int]:
        roads_in_district = []
        district_x = district['center_x']
        district_y = district['center_y']
        district_radius = district['radius']
        
        for idx, (road_x, road_y) in enumerate(road_positions):
            dist = math.sqrt((road_x - district_x) ** 2 + (road_y - district_y) ** 2)
            if dist <= district_radius * 1.2:
                roads_in_district.append(idx)
        
        return roads_in_district
    
    def _create_homes_and_people(self, districts: List[Dict]) -> Tuple[List[Node], Dict[int, int], Dict[int, int]]:
        logger.info(f"Starting _create_homes_and_people for {self.population} people")
        people = []
        node_to_household = {}
        node_to_district = {}
        
        center = self.world_size / 2
        residential_districts = [d for d in districts if d['type'] in [DistrictType.RESIDENTIAL, DistrictType.MIXED]]
        logger.info(f"Found {len(residential_districts)} residential districts")
        
        district_road_map = {}
        for district in residential_districts:
            district_road_map[district['id']] = self._find_roads_in_district(district, self.road_positions_list)
        logger.info(f"District road map created")
        
        node_id = self.next_node_id
        household_id = 0
        
        homes_per_district = self.population // len(residential_districts)
        logger.info(f"Target: {homes_per_district} people per district")
        
        for district_idx, district in enumerate(residential_districts):
            logger.info(f"Processing district {district_idx+1}/{len(residential_districts)}, ID={district['id']}")
            district_roads = district_road_map[district['id']]
            
            if not district_roads:
                logger.warning(f"District {district['id']} has no roads, skipping")
                continue
            
            logger.info(f"District {district['id']} has {len(district_roads)} roads")
            
            district_population = 0
            target_population = homes_per_district
            
            if district == residential_districts[-1]:
                target_population = self.population - len(people)
            
            logger.info(f"District {district['id']} target population: {target_population}")
            
            num_neighborhoods = max(2, len(district_roads) // 8)
            neighborhood_centers = random.sample(district_roads, min(num_neighborhoods, len(district_roads)))
            logger.info(f"District {district['id']}: creating {num_neighborhoods} neighborhoods")
            
            t0 = time.time()
            neighborhood_road_cache = {}
            for center_idx in neighborhood_centers:
                rx1, ry1 = self.road_positions_list[center_idx]
                nearby = [center_idx]
                for idx in district_roads:
                    if idx != center_idx:
                        rx2, ry2 = self.road_positions_list[idx]
                        dist_sq = (rx2 - rx1) ** 2 + (ry2 - ry1) ** 2
                        if dist_sq < 0.0625:
                            nearby.append(idx)
                neighborhood_road_cache[center_idx] = nearby
            logger.info(f"Neighborhood cache built in {time.time()-t0:.2f}s")
            
            current_neighborhood_idx = 0
            homes_in_current_neighborhood = 0
            homes_per_neighborhood = random.randint(10, 18)
            
            stuck_counter = 0
            last_progress = 0
            
            while district_population < target_population and len(people) < self.population:
                if district_population > 0 and district_population % 100 == 0:
                    logger.info(f"District {district['id']}: {district_population}/{target_population} people created")
                
                if district_population == last_progress:
                    stuck_counter += 1
                    if stuck_counter > 50:
                        logger.warning(f"District {district['id']} appears stuck at {district_population} people, moving to next district")
                        break
                else:
                    stuck_counter = 0
                    last_progress = district_population
                household_size = min(random.choice(self.household_sizes), self.population - len(people))
                
                if homes_in_current_neighborhood >= homes_per_neighborhood:
                    current_neighborhood_idx = (current_neighborhood_idx + 1) % len(neighborhood_centers)
                    homes_in_current_neighborhood = 0
                    homes_per_neighborhood = random.randint(10, 18)
                
                center_road_idx = neighborhood_centers[current_neighborhood_idx]
                nearby_roads = neighborhood_road_cache[center_road_idx]
                
                home_placed = False
                for attempt in range(35):
                    road_idx = random.choice(nearby_roads)
                    road_x, road_y = self.road_positions_list[road_idx]
                    
                    side = random.choice([-1, 1])
                    angle = random.uniform(0, 2 * math.pi)
                    
                    dist_from_city_center = math.sqrt((road_x - center) ** 2 + (road_y - center) ** 2)
                    if dist_from_city_center < self.world_size * 0.3:
                        offset_distance = random.uniform(0.06, 0.09)
                        min_home_distance = 0.10
                    else:
                        offset_distance = random.uniform(0.08, 0.13)
                        min_home_distance = 0.12
                    
                    home_x = road_x + side * offset_distance * math.cos(angle)
                    home_y = road_y + side * offset_distance * math.sin(angle)
                    
                    home_x = max(0.1, min(self.world_size - 0.1, home_x))
                    home_y = max(0.1, min(self.world_size - 0.1, home_y))
                    
                    if not self._is_position_occupied(home_x, home_y, min_distance=min_home_distance):
                        self._add_occupied_position(home_x, home_y)
                        home_placed = True
                        homes_in_current_neighborhood += 1
                        break
                
                if not home_placed:
                    logger.debug(f"Failed to place home after 35 attempts in district {district['id']}, neighborhood {current_neighborhood_idx}")
                    current_neighborhood_idx = (current_neighborhood_idx + 1) % len(neighborhood_centers)
                    homes_in_current_neighborhood = 0
                    continue
                
                home_building = Node(
                    id=self.next_node_id,
                    x=home_x, y=home_y,
                    state=NodeState.SUSCEPTIBLE,
                    node_type=NodeType.HOME,
                    home_x=home_x, home_y=home_y,
                    household_id=household_id,
                    district_id=district['id']
                )
                self.buildings[self.next_node_id] = home_building
                home_id = self.next_node_id
                self.next_node_id += 1
                
                household_members = []
                
                for i in range(household_size):
                    angle = random.uniform(0, 2 * math.pi)
                    offset = random.uniform(0, 0.003)
                    x = home_x + offset * math.cos(angle)
                    y = home_y + offset * math.sin(angle)
                    
                    x = max(0, min(self.world_size, x))
                    y = max(0, min(self.world_size, y))
                    
                    if i == 0 and household_size > 1:
                        person_type = PersonType.WORKER
                    elif household_size > 2 and i < household_size - 1:
                        person_type = random.choices(
                            [PersonType.WORKER, PersonType.STUDENT, PersonType.ELDERLY],
                            weights=[0.5, 0.3, 0.2]
                        )[0]
                    elif i == household_size - 1 and household_size > 2:
                        person_type = random.choice([PersonType.CHILD, PersonType.STUDENT])
                    else:
                        person_type = PersonType.WORKER
                    
                    if person_type == PersonType.STUDENT or person_type == PersonType.CHILD:
                        schedule_start = 8
                        schedule_end = 15
                    elif person_type == PersonType.WORKER:
                        schedule_start = 9
                        schedule_end = 17
                    else:
                        schedule_start = 10
                        schedule_end = 14
                    
                    person = Node(
                        id=node_id,
                        x=x, y=y,
                        state=NodeState.SUSCEPTIBLE,
                        node_type=NodeType.PERSON,
                        household_id=household_id,
                        district_id=district['id'],
                        home_x=home_x,
                        home_y=home_y,
                        infectivity_multiplier=random.uniform(0.8, 1.2),
                        schedule_start=schedule_start,
                        schedule_end=schedule_end,
                        person_type=person_type
                    )
                    
                    people.append(person)
                    household_members.append(node_id)
                    node_to_household[node_id] = household_id
                    node_to_district[node_id] = district['id']
                    node_id += 1
                    district_population += 1
                
                self.homes[household_id] = household_members
                household_id += 1
        
        self.next_node_id = node_id
        
        return people, node_to_household, node_to_district
    
    def _assign_workplaces_and_activities(self, people: List[Node], buildings: Dict[int, Node]):
        schools = [b.id for b in buildings.values() if b.node_type == NodeType.SCHOOL]
        offices = [b.id for b in buildings.values() if b.node_type == NodeType.OFFICE]
        markets = [b.id for b in buildings.values() if b.node_type == NodeType.MARKET]
        parks = [b.id for b in buildings.values() if b.node_type == NodeType.PARK]
        restaurants = [b.id for b in buildings.values() if b.node_type == NodeType.RESTAURANT]
        shops = [b.id for b in buildings.values() if b.node_type == NodeType.SHOP]
        community_centers = [b.id for b in buildings.values() if b.node_type == NodeType.COMMUNITY_CENTER]
        
        for person in people:
            if person.person_type == PersonType.STUDENT or person.person_type == PersonType.CHILD:
                if schools:
                    person.work_id = random.choice(schools)
                    person.hub_id = person.work_id
            elif person.person_type == PersonType.WORKER:
                if offices:
                    person.work_id = random.choice(offices)
                    person.hub_id = person.work_id
            elif person.person_type == PersonType.ELDERLY:
                if community_centers:
                    person.hub_id = random.choice(community_centers)
            
            num_favorite_places = random.randint(2, 5)
            favorite_pool = markets + parks + restaurants + shops
            if favorite_pool:
                person.favorite_places = random.sample(
                    favorite_pool,
                    min(num_favorite_places, len(favorite_pool))
                )
    
    def _create_social_network(self, people: List[Node], 
                               node_to_household: Dict[int, int],
                               k_neighbors: int, rewire_prob: float) -> Dict[int, Set[int]]:
        adjacency: Dict[int, Set[int]] = {p.id: set() for p in people}
        
        for household_members in self.homes.values():
            for i, node1 in enumerate(household_members):
                for node2 in household_members[i + 1:]:
                    adjacency[node1].add(node2)
                    adjacency[node2].add(node1)
        
        household_list = list(self.homes.keys())
        num_households = len(household_list)
        
        for i, hid in enumerate(household_list):
            for offset in range(1, min(k_neighbors // 2 + 1, num_households // 2)):
                neighbor_hid = household_list[(i + offset) % num_households]
                
                if random.random() < rewire_prob:
                    neighbor_hid = random.choice(household_list)
                
                if neighbor_hid != hid:
                    node1 = random.choice(self.homes[hid])
                    node2 = random.choice(self.homes[neighbor_hid])
                    adjacency[node1].add(node2)
                    adjacency[node2].add(node1)
        
        work_groups: Dict[int, List[int]] = {}
        for person in people:
            if person.work_id is not None:
                if person.work_id not in work_groups:
                    work_groups[person.work_id] = []
                work_groups[person.work_id].append(person.id)
        
        for workplace_id, coworkers in work_groups.items():
            if len(coworkers) > 1:
                for i, person1 in enumerate(coworkers):
                    connections = min(3, len(coworkers) - 1)
                    for _ in range(connections):
                        person2 = random.choice([p for p in coworkers if p != person1])
                        adjacency[person1].add(person2)
                        adjacency[person2].add(person1)
        
        extra_edges = int(len(people) * 0.4)
        for _ in range(extra_edges):
            person1 = random.choice(people)
            person2 = random.choice(people)
            if (person1.id != person2.id and 
                node_to_household.get(person1.id) != node_to_household.get(person2.id)):
                adjacency[person1.id].add(person2.id)
                adjacency[person2.id].add(person1.id)
        
        return adjacency
    
    def generate(self, k_neighbors: int = 4, rewire_prob: float = 0.1) -> Tuple[List[Node], Dict[int, Set[int]]]:
        logger.info("=== STARTING CITY GENERATION ===")
        start_time = time.time()
        
        t0 = time.time()
        districts = self._create_districts()
        logger.info(f"✓ Districts created: {len(districts)} districts in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        buildings = self._create_city_buildings(districts)
        self.buildings.update(buildings)
        logger.info(f"✓ Buildings created: {len(buildings)} buildings in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        people, node_to_household, node_to_district = self._create_homes_and_people(districts)
        logger.info(f"✓ Homes & people created: {len(people)} people, {len(self.homes)} homes in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        self._assign_workplaces_and_activities(people, self.buildings)
        logger.info(f"✓ Workplaces assigned in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        super_spreaders = random.sample(range(len(people)), int(len(people) * 0.05))
        for idx in super_spreaders:
            people[idx].infectivity_multiplier = 5.0
        logger.info(f"✓ Super spreaders assigned in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        adjacency = self._create_social_network(people, node_to_household, k_neighbors, rewire_prob)
        logger.info(f"✓ Social network created in {time.time()-t0:.2f}s")
        
        t0 = time.time()
        all_nodes = people + list(self.buildings.values())
        
        building_ids = {b.id for b in self.buildings.values()}
        for person in people:
            if person.hub_id and person.hub_id in building_ids:
                adjacency[person.id].add(person.hub_id)
                if person.hub_id not in adjacency:
                    adjacency[person.hub_id] = set()
                adjacency[person.hub_id].add(person.id)
            
            for fav in person.favorite_places:
                if fav in building_ids:
                    adjacency[person.id].add(fav)
                    if fav not in adjacency:
                        adjacency[fav] = set()
                    adjacency[fav].add(person.id)
        logger.info(f"✓ Building connections added in {time.time()-t0:.2f}s")
        
        total_time = time.time() - start_time
        logger.info(f"=== GENERATION COMPLETE: {total_time:.2f}s total ===")
        
        return all_nodes, adjacency, self.road_nodes, self.road_edges
