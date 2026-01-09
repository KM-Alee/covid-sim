import heapq
from typing import List, Optional
from ..models.events import Event

class OptimizedEventQueue:
    """
    Optimized Priority Queue using binary heap.
    Supports O(log n) insertion and O(log n) deletion of minimum.
    Used for efficient event-driven simulation scheduling.
    """
    
    def __init__(self):
        self.heap: List[Event] = []
        self._counter = 0
    
    def push(self, event: Event):
        """Push event onto queue - O(log n)"""
        heapq.heappush(self.heap, (event.time, self._counter, event))
        self._counter += 1
    
    def pop(self) -> Optional[Event]:
        """Pop earliest event - O(log n)"""
        if self.heap:
            _, _, event = heapq.heappop(self.heap)
            return event
        return None
    
    def peek(self) -> Optional[Event]:
        """Peek at earliest event without removing - O(1)"""
        if self.heap:
            _, _, event = self.heap[0]
            return event
        return None
    
    def peek_time(self) -> Optional[int]:
        """Get time of earliest event - O(1)"""
        if self.heap:
            return self.heap[0][0]
        return None
    
    def __len__(self) -> int:
        return len(self.heap)
    
    def __bool__(self) -> bool:
        return len(self.heap) > 0
    
    def clear(self):
        """Clear all events - O(1)"""
        self.heap.clear()
        self._counter = 0
