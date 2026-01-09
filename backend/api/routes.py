from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import uuid
import logging
import time
from typing import Dict

from ..core.simulation import Simulation
from ..core.config import SimulationConfig

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')

router = APIRouter()

active_simulations: Dict[str, Simulation] = {}

@router.post("/init")
async def initialize_simulation(config: dict):
    """Initialize a new simulation"""
    logger.info(f"🚀 /init endpoint called with config: {config}")
    t_start = time.time()
    
    default_config = SimulationConfig()
    sim_config = SimulationConfig(
        population=config.get('population', default_config.population),
        k_neighbors=config.get('neighbors', default_config.k_neighbors),
        rewire_prob=config.get('rewire', default_config.rewire_prob),
        infection_prob=config.get('infection_prob', default_config.infection_prob),
        incubation_period=config.get('incubation', default_config.incubation_period),
        recovery_period=config.get('recovery', default_config.recovery_period),
        num_markets=config.get('num_markets', default_config.num_markets),
        num_schools=config.get('num_schools', default_config.num_schools),
        num_hospitals=config.get('num_hospitals', default_config.num_hospitals),
        num_districts=config.get('num_districts', default_config.num_districts),
        world_size=config.get('world_size', default_config.world_size),
        waning_immunity_days=config.get('waning_immunity_days', default_config.waning_immunity_days),
        speed_multiplier=config.get('speed_multiplier', default_config.speed_multiplier)
    )
    logger.info(f"Config created in {time.time()-t_start:.2f}s")
    
    t0 = time.time()
    simulation = Simulation(sim_config)
    logger.info(f"Simulation object created in {time.time()-t0:.2f}s")
    
    simulation_id = str(uuid.uuid4())
    active_simulations[simulation_id] = simulation
    
    t0 = time.time()
    topology = simulation.get_topology()
    logger.info(f"Topology retrieved in {time.time()-t0:.2f}s")
    logger.info(f"✅ Total /init time: {time.time()-t_start:.2f}s")
    
    return {
        'simulation_id': simulation_id,
        'topology': topology
    }

@router.websocket("/ws/{simulation_id}")
async def websocket_endpoint(websocket: WebSocket, simulation_id: str):
    """WebSocket endpoint for real-time simulation updates"""
    await websocket.accept()
    
    if simulation_id not in active_simulations:
        await websocket.close(code=4000)
        return
    
    sim = active_simulations[simulation_id]
    
    await websocket.send_json({
        'type': 'init',
        'topology': sim.get_topology(),
        'states': sim.get_states(),
        'positions': sim.get_positions(),
        'quarantined': sim.get_quarantined(),
        'statistics': sim.get_statistics(),
        'history': sim.get_history(),
        'finished': False
    })
    
    running_task = None
    
    async def run_simulation_loop():
        """Inner loop for running simulation"""
        while True:
            try:
                has_active = sim.step()
            except Exception as e:
                print(f"ERROR in sim.step(): {e}")
                import traceback
                traceback.print_exc()
                break
            
            try:
                await websocket.send_json({
                    'type': 'update',
                    'states': sim.get_states(),
                    'positions': sim.get_positions(),
                    'quarantined': sim.get_quarantined(),
                    'statistics': sim.get_statistics(),
                    'history': sim.get_history(),
                    'finished': not has_active
                })
            except Exception as e:
                print(f"ERROR sending update: {e}")
                break
            
            if not has_active:
                break
            
            delay = 0.05 / sim.config.speed_multiplier
            await asyncio.sleep(delay)
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data['action'] == 'play':
                if running_task is None or running_task.done():
                    running_task = asyncio.create_task(run_simulation_loop())
            
            elif data['action'] == 'pause':
                if running_task and not running_task.done():
                    running_task.cancel()
                    try:
                        await running_task
                    except asyncio.CancelledError:
                        pass
                    running_task = None
            
            elif data['action'] == 'step':
                if running_task:
                    running_task.cancel()
                    running_task = None
                
                has_active = sim.step()
                await websocket.send_json({
                    'type': 'update',
                    'states': sim.get_states(),
                    'positions': sim.get_positions(),
                    'quarantined': sim.get_quarantined(),
                    'statistics': sim.get_statistics(),
                    'history': sim.get_history(),
                    'finished': not has_active
                })
            
            elif data['action'] == 'set_speed':
                speed = float(data.get('speed', 1.0))
                sim.config.speed_multiplier = max(0.1, min(5.0, speed))
                await websocket.send_json({
                    'type': 'notification',
                    'message': f'Speed set to {sim.config.speed_multiplier:.1f}x'
                })
            
            elif data['action'] == 'vaccinate':
                count = int(data.get('count', 10))
                vaccinated = sim.vaccinate(count)
                await websocket.send_json({
                    'type': 'notification',
                    'message': f'Vaccinated {vaccinated} people'
                })
                await websocket.send_json({
                    'type': 'update',
                    'states': sim.get_states(),
                    'positions': sim.get_positions(),
                    'quarantined': sim.get_quarantined(),
                    'statistics': sim.get_statistics(),
                    'history': sim.get_history(),
                    'finished': False
                })
            
            elif data['action'] == 'quarantine':
                count = sim.quarantine()
                await websocket.send_json({
                    'type': 'notification',
                    'message': f'Quarantined {count} active cases'
                })
                await websocket.send_json({
                    'type': 'update',
                    'states': sim.get_states(),
                    'positions': sim.get_positions(),
                    'quarantined': sim.get_quarantined(),
                    'statistics': sim.get_statistics(),
                    'history': sim.get_history(),
                    'finished': False
                })
            
            elif data['action'] == 'reset':
                if running_task:
                    running_task.cancel()
                    running_task = None
                
                params = data.get('params', {})
                default_config = SimulationConfig()
                new_config = SimulationConfig(
                    population=params.get('population', default_config.population),
                    k_neighbors=params.get('neighbors', default_config.k_neighbors),
                    rewire_prob=params.get('rewire', default_config.rewire_prob),
                    infection_prob=params.get('infection_prob', default_config.infection_prob),
                    incubation_period=params.get('incubation', default_config.incubation_period),
                    recovery_period=params.get('recovery', default_config.recovery_period),
                    num_markets=params.get('num_markets', default_config.num_markets),
                    num_schools=params.get('num_schools', default_config.num_schools),
                    num_hospitals=params.get('num_hospitals', default_config.num_hospitals),
                    num_districts=params.get('num_districts', default_config.num_districts),
                    world_size=params.get('world_size', default_config.world_size),
                    waning_immunity_days=params.get('waning_immunity_days', default_config.waning_immunity_days),
                    speed_multiplier=params.get('speed_multiplier', default_config.speed_multiplier)
                )
                
                sim = Simulation(new_config)
                active_simulations[simulation_id] = sim
                
                await websocket.send_json({
                    'type': 'init',
                    'topology': sim.get_topology(),
                    'states': sim.get_states(),
                    'positions': sim.get_positions(),
                    'quarantined': sim.get_quarantined(),
                    'statistics': sim.get_statistics(),
                    'history': sim.get_history(),
                    'finished': False
                })
    
    except WebSocketDisconnect:
        if running_task:
            running_task.cancel()
