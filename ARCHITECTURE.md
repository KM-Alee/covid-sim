# Epidemic Simulation - Architecture Overview

## Project Structure

### Backend (`/backend`)

```
backend/
├── main.py                      # FastAPI application entry point
├── models/                      # Data models
│   ├── node.py                 # Node states and types
│   └── events.py               # Event system
├── core/                        # Core simulation logic
│   ├── simulation.py           # Main simulation engine
│   └── config.py               # Configuration
├── data_structures/             # Advanced DSA implementations
│   ├── spatial_hash.py         # O(1) spatial queries
│   ├── disjoint_set.py         # Union-Find for communities
│   └── event_queue.py          # Priority queue for events
├── services/                    # Business logic
│   ├── world_gen.py            # Organic world generation
│   ├── disease_spread.py       # Disease transmission
│   └── interventions.py        # Quarantine & vaccination
└── api/                         # REST & WebSocket endpoints
    └── routes.py
```

## Key Data Structures & Algorithms

### 1. **Spatial Hash Grid** (`data_structures/spatial_hash.py`)
- **Purpose**: Fast neighbor queries for disease transmission
- **Complexity**: O(1) average case for insertions, updates, and radius queries
- **Use**: Divides 2D space into cells for efficient spatial lookups
- **Performance**: Replaces O(n) brute force with O(k) where k = nearby nodes

### 2. **Disjoint Set (Union-Find)** (`data_structures/disjoint_set.py`)
- **Purpose**: Community/household detection and clustering
- **Complexity**: O(α(n)) for union and find operations (nearly constant time)
- **Features**: Path compression + union by rank
- **Use**: Efficiently manages household connections

### 3. **Priority Queue** (`data_structures/event_queue.py`)
- **Purpose**: Event-driven simulation scheduling
- **Complexity**: O(log n) for push/pop operations
- **Use**: Manages disease state transitions (exposed → infectious → recovered)

### 4. **Poisson Disc Sampling** (`services/world_gen.py`)
- **Purpose**: Natural, organic city layout generation
- **Result**: Replaces grid-based layout with realistic spatial distribution
- **Algorithm**: Dart-throwing algorithm with spatial hashing

## Performance Optimizations

### Backend
1. **Spatial partitioning** for O(1) neighbor lookups instead of O(n)
2. **Cached adjacency lists** for fast edge traversal
3. **Set-based state tracking** for O(1) state queries
4. **Batch updates** to minimize WebSocket overhead
5. **Pre-computed infectivity factors** to avoid runtime calculations

### Frontend
1. **Batch DOM updates** for node state changes
2. **Disabled physics engine** for static layouts
3. **Optimized chart updates** with `animation: 0`
4. **Hidden edges** to reduce rendering overhead
5. **Coordinate caching** to minimize recalculations

## Simulation Features

### Disease Model (SEIR)
- **S**: Susceptible → can be infected
- **E**: Exposed → incubating, not yet infectious
- **I**: Infectious → actively spreading disease
- **R**: Recovered → immune (with waning immunity)

### Advanced Features
1. **Speed Control**: Adjustable simulation speed (0.1x to 3.0x)
2. **Social Distancing**: Automatic lockdown when infection rate > 5%
3. **Quarantine**: Isolates infectious individuals
4. **Vaccination**: Mass vaccination campaigns
5. **Waning Immunity**: Recovered individuals become susceptible after 90 days
6. **Super-spreaders**: 5% of population has 5x infectivity
7. **Household Structure**: Realistic family clusters
8. **Daily Schedules**: Work/school hours with staggered start times

### Social Hubs
- **Markets**: High-traffic commercial areas
- **Schools**: Student gathering points
- **Hospitals**: Treatment centers

## API Endpoints

### REST
- `POST /init` - Initialize new simulation
  - Returns: `simulation_id` and initial `topology`

### WebSocket
- `WS /ws/{simulation_id}` - Real-time simulation updates

#### Actions (Client → Server)
- `play` - Start simulation
- `pause` - Pause simulation
- `step` - Single step
- `set_speed` - Change speed multiplier
- `vaccinate` - Vaccinate population
- `quarantine` - Quarantine infectious
- `reset` - Reset with new parameters

#### Messages (Server → Client)
- `init` - Initial state
- `update` - Simulation frame update
- `notification` - Status messages

## Running the Application

```bash
# Start backend
python3 -m backend.main

# Access frontend
http://localhost:8081
```

## Technical Stack

- **Backend**: FastAPI, Python 3.13, asyncio
- **Frontend**: Vanilla JS, Vis.js, Chart.js
- **Communication**: WebSocket for real-time updates
- **Data Structures**: Custom implementations for performance

## Performance Metrics

- **Population**: 3000 nodes
- **Update Rate**: ~150ms per hour (6.7 FPS at 1x speed)
- **Memory**: Optimized with slots and efficient data structures
- **Latency**: < 10ms for WebSocket updates
