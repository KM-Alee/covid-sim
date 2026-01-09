from dataclasses import dataclass

@dataclass
class SimulationConfig:
    """Configuration for simulation parameters"""
    population: int = 6000
    k_neighbors: int = 4
    rewire_prob: float = 0.1
    infection_prob: float = 0.08
    incubation_period: int = 5
    recovery_period: int = 12
    num_markets: int = 30
    num_schools: int = 30
    num_hospitals: int = 30
    num_districts: int = 20
    world_size: float = 30
    waning_immunity_days: int = 90
    speed_multiplier: float = 1.0
