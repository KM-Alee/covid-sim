import random
import math
import logging
from typing import Dict, List, Tuple, Set
from collections import defaultdict
import heapq

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')

class RoadNetwork:
    
    def __init__(self, world_size: float, grid_spacing: float = 0.25):
        self.world_size = world_size
        self.grid_spacing = grid_spacing
        self.nodes: Dict[int, Tuple[float, float]] = {}
        self.edges: Dict[int, Set[int]] = defaultdict(set)
        self.node_id_counter = 0
        self.main_arteries: Set[Tuple[int, int]] = set()
        
    def generate_road_grid(self) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, Set[int]]]:
        center = self.world_size / 2
        main_road_spacing = self.grid_spacing * 3
        side_street_spacing = self.grid_spacing
        
        num_main_streets = int(self.world_size / main_road_spacing) + 1
        num_side_streets = int(self.world_size / side_street_spacing) + 1
        
        node_grid = {}
        main_road_nodes = set()
        
        for i in range(num_side_streets):
            for j in range(num_side_streets):
                x = i * side_street_spacing
                y = j * side_street_spacing
                
                is_main_road_x = (i % 3 == 0)
                is_main_road_y = (j % 3 == 0)
                is_main_road = is_main_road_x or is_main_road_y
                
                dist_to_center = math.sqrt((x - center) ** 2 + (y - center) ** 2)
                
                if is_main_road:
                    jitter = random.uniform(-0.01, 0.01)
                else:
                    if dist_to_center < center * 0.4:
                        jitter = random.uniform(-0.015, 0.015)
                    else:
                        jitter = random.uniform(-0.025, 0.025)
                
                x += jitter
                y += jitter
                
                x = max(0, min(self.world_size, x))
                y = max(0, min(self.world_size, y))
                
                node_id = self.node_id_counter
                self.nodes[node_id] = (x, y)
                node_grid[(i, j)] = node_id
                
                if is_main_road:
                    main_road_nodes.add(node_id)
                
                self.node_id_counter += 1
        
        for i in range(num_side_streets):
            for j in range(num_side_streets):
                current = node_grid[(i, j)]
                
                if i < num_side_streets - 1:
                    right = node_grid[(i + 1, j)]
                    self.edges[current].add(right)
                    self.edges[right].add(current)
                    
                    if current in main_road_nodes and right in main_road_nodes:
                        self.main_arteries.add(tuple(sorted([current, right])))
                
                if j < num_side_streets - 1:
                    down = node_grid[(i, j + 1)]
                    self.edges[current].add(down)
                    self.edges[down].add(current)
                    
                    if current in main_road_nodes and down in main_road_nodes:
                        self.main_arteries.add(tuple(sorted([current, down])))
        
        center_i = num_side_streets // 2
        center_j = num_side_streets // 2
        
        for i in range(max(0, center_i - 3), min(num_side_streets, center_i + 4)):
            for j in range(max(0, center_j - 3), min(num_side_streets, center_j + 4)):
                dist_to_center = abs(i - center_i) + abs(j - center_j)
                
                if dist_to_center <= 3:
                    current = node_grid[(i, j)]
                    
                    if i > 0 and j > 0 and (i - 1, j - 1) in node_grid:
                        diag1 = node_grid[(i - 1, j - 1)]
                        if random.random() < 0.4:
                            self.edges[current].add(diag1)
                            self.edges[diag1].add(current)
                    
                    if i < num_side_streets - 1 and j > 0 and (i + 1, j - 1) in node_grid:
                        diag2 = node_grid[(i + 1, j - 1)]
                        if random.random() < 0.4:
                            self.edges[current].add(diag2)
                            self.edges[diag2].add(current)
        
        num_ring_nodes = 24
        ring_radius = self.world_size * 0.35
        for i in range(num_ring_nodes):
            angle = (i / num_ring_nodes) * 2 * math.pi
            x = center + ring_radius * math.cos(angle)
            y = center + ring_radius * math.sin(angle)
            
            x = max(0, min(self.world_size, x))
            y = max(0, min(self.world_size, y))
            
            node_id = self.node_id_counter
            self.nodes[node_id] = (x, y)
            self.node_id_counter += 1
            
            prev_ring_node = self.node_id_counter - 2 if i > 0 else node_id + num_ring_nodes - 1
            if i > 0:
                self.edges[node_id].add(prev_ring_node)
                self.edges[prev_ring_node].add(node_id)
                self.main_arteries.add(tuple(sorted([node_id, prev_ring_node])))
        
        first_ring = self.node_id_counter - num_ring_nodes
        last_ring = self.node_id_counter - 1
        self.edges[first_ring].add(last_ring)
        self.edges[last_ring].add(first_ring)
        self.main_arteries.add(tuple(sorted([first_ring, last_ring])))
        
        return self.nodes, self.edges
    
    def get_nearest_road_node(self, x: float, y: float) -> int:
        min_dist = float('inf')
        nearest = 0
        
        for node_id, (nx, ny) in self.nodes.items():
            dist = math.sqrt((nx - x) ** 2 + (ny - y) ** 2)
            if dist < min_dist:
                min_dist = dist
                nearest = node_id
        
        return nearest
    
    def find_path(self, start_id: int, end_id: int) -> List[int]:
        if start_id not in self.nodes or end_id not in self.nodes:
            return []
        
        if start_id == end_id:
            return [start_id]
        
        def heuristic(node_id):
            x1, y1 = self.nodes[node_id]
            x2, y2 = self.nodes[end_id]
            return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        
        open_set = [(0, start_id)]
        came_from = {}
        g_score = {start_id: 0}
        f_score = {start_id: heuristic(start_id)}
        
        visited = set()
        
        while open_set:
            _, current = heapq.heappop(open_set)
            
            if current in visited:
                continue
            visited.add(current)
            
            if current == end_id:
                path = []
                while current in came_from:
                    path.append(current)
                    current = came_from[current]
                path.append(start_id)
                return list(reversed(path))
            
            for neighbor in self.edges[current]:
                x1, y1 = self.nodes[current]
                x2, y2 = self.nodes[neighbor]
                tentative_g = g_score[current] + math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
                
                if neighbor not in g_score or tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score[neighbor] = tentative_g + heuristic(neighbor)
                    heapq.heappush(open_set, (f_score[neighbor], neighbor))
        
        return []
