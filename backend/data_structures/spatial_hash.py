from typing import Dict, List, Set, Tuple
from collections import defaultdict
import math

class SpatialHashGrid:
    """
    Spatial Hash Grid for O(1) average-case neighbor queries.
    Divides 2D space into cells and maps nodes to cells.
    Essential DSA for fast spatial queries in simulations.
    """
    
    def __init__(self, cell_size: float = 0.1):
        self.cell_size = cell_size
        self.grid: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
        self.node_positions: Dict[int, Tuple[float, float]] = {}
        self.node_cells: Dict[int, Tuple[int, int]] = {}
    
    def _get_cell(self, x: float, y: float) -> Tuple[int, int]:
        return (
            int(math.floor(x / self.cell_size)),
            int(math.floor(y / self.cell_size))
        )
    
    def insert(self, node_id: int, x: float, y: float):
        """Insert or update node position - O(1)"""
        if node_id in self.node_cells:
            self.remove(node_id)
        
        cell = self._get_cell(x, y)
        self.grid[cell].add(node_id)
        self.node_positions[node_id] = (x, y)
        self.node_cells[node_id] = cell
    
    def remove(self, node_id: int):
        """Remove node from grid - O(1)"""
        if node_id in self.node_cells:
            cell = self.node_cells[node_id]
            self.grid[cell].discard(node_id)
            if not self.grid[cell]:
                del self.grid[cell]
            del self.node_cells[node_id]
            del self.node_positions[node_id]
    
    def update(self, node_id: int, x: float, y: float):
        """Update node position - O(1) if cell doesn't change"""
        if node_id not in self.node_cells:
            self.insert(node_id, x, y)
            return
        
        old_cell = self.node_cells[node_id]
        new_cell = self._get_cell(x, y)
        
        if old_cell != new_cell:
            self.grid[old_cell].discard(node_id)
            if not self.grid[old_cell]:
                del self.grid[old_cell]
            self.grid[new_cell].add(node_id)
            self.node_cells[node_id] = new_cell
        
        self.node_positions[node_id] = (x, y)
    
    def query_radius(self, x: float, y: float, radius: float) -> List[int]:
        """
        Query all nodes within radius - O(k) where k is result size
        Much faster than O(n) brute force for localized queries
        """
        result = []
        center_cell = self._get_cell(x, y)
        cell_radius = int(math.ceil(radius / self.cell_size))
        
        for dx in range(-cell_radius, cell_radius + 1):
            for dy in range(-cell_radius, cell_radius + 1):
                cell = (center_cell[0] + dx, center_cell[1] + dy)
                if cell in self.grid:
                    for node_id in self.grid[cell]:
                        nx, ny = self.node_positions[node_id]
                        dist_sq = (nx - x) ** 2 + (ny - y) ** 2
                        if dist_sq <= radius ** 2:
                            result.append(node_id)
        
        return result
    
    def query_neighbors(self, node_id: int, radius: float) -> List[int]:
        """Query neighbors around a specific node"""
        if node_id not in self.node_positions:
            return []
        x, y = self.node_positions[node_id]
        neighbors = self.query_radius(x, y, radius)
        return [n for n in neighbors if n != node_id]
    
    def get_nearby_cells(self, node_id: int) -> List[int]:
        """Get all nodes in same and adjacent cells - O(1) + O(k)"""
        if node_id not in self.node_cells:
            return []
        
        cell = self.node_cells[node_id]
        result = []
        
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                adjacent_cell = (cell[0] + dx, cell[1] + dy)
                if adjacent_cell in self.grid:
                    result.extend(self.grid[adjacent_cell])
        
        return [n for n in result if n != node_id]
