from typing import Dict, Set, List

class DisjointSet:
    """
    Disjoint Set (Union-Find) with path compression and union by rank.
    Used for efficient community/household clustering - O(α(n)) operations.
    Essential for detecting connected components in social networks.
    """
    
    def __init__(self):
        self.parent: Dict[int, int] = {}
        self.rank: Dict[int, int] = {}
        self.size: Dict[int, int] = {}
    
    def make_set(self, x: int):
        """Create a new set with single element - O(1)"""
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0
            self.size[x] = 1
    
    def find(self, x: int) -> int:
        """Find set representative with path compression - O(α(n))"""
        if x not in self.parent:
            self.make_set(x)
            return x
        
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]
    
    def union(self, x: int, y: int) -> bool:
        """Union two sets by rank - O(α(n))"""
        root_x = self.find(x)
        root_y = self.find(y)
        
        if root_x == root_y:
            return False
        
        if self.rank[root_x] < self.rank[root_y]:
            root_x, root_y = root_y, root_x
        
        self.parent[root_y] = root_x
        self.size[root_x] += self.size[root_y]
        
        if self.rank[root_x] == self.rank[root_y]:
            self.rank[root_x] += 1
        
        return True
    
    def connected(self, x: int, y: int) -> bool:
        """Check if two elements are in same set - O(α(n))"""
        return self.find(x) == self.find(y)
    
    def get_size(self, x: int) -> int:
        """Get size of set containing x - O(α(n))"""
        root = self.find(x)
        return self.size[root]
    
    def get_components(self) -> Dict[int, Set[int]]:
        """Get all connected components - O(n)"""
        components: Dict[int, Set[int]] = {}
        for node in self.parent:
            root = self.find(node)
            if root not in components:
                components[root] = set()
            components[root].add(node)
        return components
    
    def get_component_sizes(self) -> List[int]:
        """Get sizes of all components - O(n)"""
        roots = set()
        for node in self.parent:
            roots.add(self.find(node))
        return [self.size[root] for root in roots]
