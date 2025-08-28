from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Tuple, Optional
import asyncio
import json
import math
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, func, delete
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.future import select
import aiosqlite
import random

# -----------------------------
# Database setup
# -----------------------------
DATABASE_URL = "sqlite+aiosqlite:///./fleet.db"
Base = declarative_base()

# -----------------------------
# Constants
# -----------------------------
STATUS_PENDING = "PENDING"
STATUS_ASSIGNED = "ASSIGNED"
STATUS_IN_PROGRESS = "IN_PROGRESS"  # moving to dropoff
STATUS_DELIVERED = "DELIVERED"

# Simulation settings
SPEED_KMH = 30.0  # simulated speed
UPDATE_INTERVAL_SEC = 1.0  # how often driver position updates
ARRIVAL_THRESHOLD_KM = 0.1  # when considered "arrived"

# Traffic simulation settings
TRAFFIC_JAM_RADIUS_KM = 0.5  # radius of traffic jam effect
TRAFFIC_JAM_SPEED_MULTIPLIER = 0.2  # speed reduction in traffic jam
TRAFFIC_JAM_DURATION_SEC = 300  # how long traffic jams last (5 minutes)

# Chennai bounds (approx) for seeding drivers
CHENNAI_LAT_MIN, CHENNAI_LAT_MAX = 12.90, 13.15
CHENNAI_LON_MIN, CHENNAI_LON_MAX = 80.15, 80.30

# -----------------------------
# Models
# -----------------------------
class Driver(Base):
    __tablename__ = "drivers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # AVAILABLE, ON_DELIVERY, OFFLINE
    last_updated = Column(DateTime, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
        }


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    pickup_lat = Column(Float, nullable=False)
    pickup_lon = Column(Float, nullable=False)
    dropoff_lat = Column(Float, nullable=False)
    dropoff_lon = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # PENDING, ASSIGNED, IN_PROGRESS, DELIVERED
    assigned_driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=True)
    created_at = Column(DateTime, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "pickup_lat": self.pickup_lat,
            "pickup_lon": self.pickup_lon,
            "dropoff_lat": self.dropoff_lat,
            "dropoff_lon": self.dropoff_lon,
            "status": self.status,
            "assigned_driver_id": self.assigned_driver_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TrafficJam(Base):
    __tablename__ = "traffic_jams"

    id = Column(Integer, primary_key=True, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius_km = Column(Float, nullable=False, default=TRAFFIC_JAM_RADIUS_KM)
    severity = Column(Float, nullable=False, default=TRAFFIC_JAM_SPEED_MULTIPLIER)  # speed multiplier
    created_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_active = Column(Integer, nullable=False, default=1)  # 1 for active, 0 for inactive

    def to_dict(self):
        return {
            "id": self.id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "radius_km": self.radius_km,
            "severity": self.severity,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "is_active": bool(self.is_active),
        }


# -----------------------------
# WebSocket Manager
# -----------------------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception:
                # Remove dead connections
                self.disconnect(connection)


# -----------------------------
# Initialize app & DB
# -----------------------------
app = FastAPI(title="Delivery Fleet Simulator API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = ConnectionManager()

engine = create_async_engine(DATABASE_URL, echo=True)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# -----------------------------
# Helpers
# -----------------------------
def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate the great circle distance between two points on the earth in KM."""
    R = 6371.0
    dLat = math.radians(lat2 - lat1)
    dLon = math.radians(lon2 - lon1)
    a = (
        math.sin(dLat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dLon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def km_to_degree_lat(km: float) -> float:
    return km / 111.0


def km_to_degree_lon(km: float, latitude: float) -> float:
    return km / (111.0 * max(0.1, math.cos(math.radians(latitude))))


def calculate_bearing(lat1, lon1, lat2, lon2):
    """Calculate the bearing from point 1 to point 2 in degrees."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlon_rad = math.radians(lon2 - lon1)
    
    y = math.sin(dlon_rad) * math.cos(lat2_rad)
    x = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon_rad)
    
    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360) % 360


def find_waypoint_around_traffic(start_lat, start_lon, end_lat, end_lon, traffic_lat, traffic_lon, traffic_radius_km):
    """
    Find a waypoint that avoids the traffic jam by going around it.
    Returns a waypoint that's perpendicular to the direct route and outside the traffic radius.
    """
    # Calculate direct bearing from start to end
    direct_bearing = calculate_bearing(start_lat, start_lon, end_lat, end_lon)
    
    # Calculate bearing from traffic center to start point
    traffic_to_start_bearing = calculate_bearing(traffic_lat, traffic_lon, start_lat, start_lon)
    
    # Choose perpendicular direction (90 degrees) to go around traffic
    # We'll try both directions and pick the one that's closer to the destination
    perpendicular1 = (traffic_to_start_bearing + 90) % 360
    perpendicular2 = (traffic_to_start_bearing - 90) % 360
    
    # Calculate waypoints in both directions
    waypoint_distance_km = traffic_radius_km * 1.5  # Go a bit further than the radius
    
    waypoint1_lat = start_lat + (waypoint_distance_km / 111.0) * math.cos(math.radians(perpendicular1))
    waypoint1_lon = start_lon + (waypoint_distance_km / (111.0 * math.cos(math.radians(start_lat)))) * math.sin(math.radians(perpendicular1))
    
    waypoint2_lat = start_lat + (waypoint_distance_km / 111.0) * math.cos(math.radians(perpendicular2))
    waypoint2_lon = start_lon + (waypoint_distance_km / (111.0 * math.cos(math.radians(start_lat)))) * math.sin(math.radians(perpendicular2))
    
    # Choose the waypoint that results in shorter total distance
    total_dist1 = haversine_distance(start_lat, start_lon, waypoint1_lat, waypoint1_lon) + haversine_distance(waypoint1_lat, waypoint1_lon, end_lat, end_lon)
    total_dist2 = haversine_distance(start_lat, start_lon, waypoint2_lat, waypoint2_lon) + haversine_distance(waypoint2_lat, waypoint2_lon, end_lat, end_lon)
    
    if total_dist1 < total_dist2:
        return waypoint1_lat, waypoint1_lon
    else:
        return waypoint2_lat, waypoint2_lon


async def get_active_traffic_jams():
    """Get all active traffic jams."""
    async with async_session() as session:
        result = await session.execute(
            select(TrafficJam).where(
                TrafficJam.is_active == 1,
                TrafficJam.expires_at > datetime.utcnow()
            )
        )
        return result.scalars().all()


async def check_traffic_impact(lat, lon):
    """Check if a location is affected by any traffic jam and return the speed multiplier."""
    traffic_jams = await get_active_traffic_jams()
    
    for jam in traffic_jams:
        distance = haversine_distance(lat, lon, jam.latitude, jam.longitude)
        if distance <= jam.radius_km:
            return jam.severity  # Return the speed multiplier (0.2 = 20% speed)
    
    return 1.0  # No traffic impact, normal speed


async def calculate_route_with_traffic_avoidance(start_lat, start_lon, end_lat, end_lon):
    """
    Calculate a route from start to end, avoiding traffic jams.
    Returns a list of waypoints including the start and end points.
    """
    traffic_jams = await get_active_traffic_jams()
    
    if not traffic_jams:
        # No traffic, direct route
        return [(start_lat, start_lon), (end_lat, end_lon)]
    
    # Check if direct route is blocked by traffic
    direct_route_blocked = False
    blocking_jam = None
    
    # Sample points along the direct route to check for traffic
    num_samples = 10
    for i in range(num_samples + 1):
        t = i / num_samples
        sample_lat = start_lat + t * (end_lat - start_lat)
        sample_lon = start_lon + t * (end_lon - start_lon)
        
        for jam in traffic_jams:
            distance = haversine_distance(sample_lat, sample_lon, jam.latitude, jam.longitude)
            if distance <= jam.radius_km:
                direct_route_blocked = True
                blocking_jam = jam
                break
        
        if direct_route_blocked:
            break
    
    if not direct_route_blocked:
        # Direct route is clear
        return [(start_lat, start_lon), (end_lat, end_lon)]
    
    # Route is blocked, find waypoint around the traffic
    waypoint_lat, waypoint_lon = find_waypoint_around_traffic(
        start_lat, start_lon, end_lat, end_lon,
        blocking_jam.latitude, blocking_jam.longitude, blocking_jam.radius_km
    )
    
    return [(start_lat, start_lon), (waypoint_lat, waypoint_lon), (end_lat, end_lon)]


async def find_nearest_driver(pickup_lat, pickup_lon):
    """Find the nearest available driver to a pickup location."""
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.status == "AVAILABLE"))
        available_drivers = result.scalars().all()

        if not available_drivers:
            return None

        nearest_driver = None
        min_distance = float("inf")

        for driver in available_drivers:
            distance = haversine_distance(pickup_lat, pickup_lon, driver.latitude, driver.longitude)
            if distance < min_distance:
                min_distance = distance
                nearest_driver = driver

        return nearest_driver


async def assign_driver_to_order(order_id, driver_id):
    """Assign a driver to an order and update their statuses."""
    async with async_session() as session:
        # Get the order
        result = await session.execute(select(Order).where(Order.id == order_id))
        order = result.scalar_one_or_none()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        # Get the driver
        result = await session.execute(select(Driver).where(Driver.id == driver_id))
        driver = result.scalar_one_or_none()
        if not driver:
            raise HTTPException(status_code=404, detail="Driver not found")

        # Update order status and assign driver
        order.status = STATUS_ASSIGNED
        order.assigned_driver_id = driver_id

        # Update driver status
        driver.status = "ON_DELIVERY"
        driver.last_updated = datetime.utcnow()
        await session.commit()

        return order, driver


async def seed_drivers_if_empty():
    """Seed a few drivers in Chennai if none exist."""
    async with async_session() as session:
        result = await session.execute(select(func.count(Driver.id)))
        count = result.scalar() or 0
        if count > 0:
            return

        now = datetime.utcnow()
        drivers = []
        for i in range(1, 11):
            lat = random.uniform(CHENNAI_LAT_MIN, CHENNAI_LAT_MAX)
            lon = random.uniform(CHENNAI_LON_MIN, CHENNAI_LON_MAX)
            drivers.append(
                Driver(
                    id=i,
                    name=f"Driver D{i}",
                    latitude=lat,
                    longitude=lon,
                    status="AVAILABLE",
                    last_updated=now,
                )
            )
        session.add_all(drivers)
        await session.commit()


async def broadcast_order_update(order: Order):
    message = {"type": "ORDER_UPDATED", "payload": order.to_dict()}
    await manager.broadcast(json.dumps(message))


async def broadcast_driver_update(driver: Driver):
    message = {"type": "DRIVER_UPDATE", "payload": driver.to_dict()}
    await manager.broadcast(json.dumps(message))


async def broadcast_traffic_jam_update(traffic_jam: TrafficJam):
    message = {"type": "TRAFFIC_JAM_UPDATE", "payload": traffic_jam.to_dict()}
    await manager.broadcast(json.dumps(message))


async def get_driver_by_id(session: AsyncSession, driver_id: int) -> Driver | None:
    result = await session.execute(select(Driver).where(Driver.id == driver_id))
    return result.scalar_one_or_none()


async def get_order_by_id(session: AsyncSession, order_id: int) -> Order | None:
    result = await session.execute(select(Order).where(Order.id == order_id))
    return result.scalar_one_or_none()


async def simulate_trip(order_id: int):
    """Simulate driver movement: current -> pickup -> dropoff, update DB and broadcast."""
    try:
        async with async_session() as session:
            order = await get_order_by_id(session, order_id)
            if not order or order.assigned_driver_id is None:
                return

            driver = await get_driver_by_id(session, order.assigned_driver_id)
            if not driver:
                return

            async def move_toward_with_route(target_lat: float, target_lon: float, route_waypoints: List[Tuple[float, float]]) -> None:
                nonlocal driver
                
                # If we have waypoints, follow them; otherwise go direct
                if len(route_waypoints) > 2:
                    # Multi-waypoint route (avoiding traffic)
                    for i, (waypoint_lat, waypoint_lon) in enumerate(route_waypoints[1:], 1):
                        await move_toward_single_point(waypoint_lat, waypoint_lon)
                else:
                    # Direct route
                    await move_toward_single_point(target_lat, target_lon)

            async def move_toward_single_point(target_lat: float, target_lon: float) -> None:
                nonlocal driver
                while True:
                    dist_km = haversine_distance(driver.latitude, driver.longitude, target_lat, target_lon)
                    if dist_km <= ARRIVAL_THRESHOLD_KM:
                        driver.latitude = target_lat
                        driver.longitude = target_lon
                        driver.last_updated = datetime.utcnow()
                        await session.commit()
                        await broadcast_driver_update(driver)
                        break

                    # Check for traffic impact at current position
                    speed_multiplier = await check_traffic_impact(driver.latitude, driver.longitude)
                    effective_speed_kmh = SPEED_KMH * speed_multiplier
                    
                    step_km = effective_speed_kmh * (UPDATE_INTERVAL_SEC / 3600.0)
                    km_per_deg_lat = 111.0
                    km_per_deg_lon = 111.0 * max(0.1, math.cos(math.radians(driver.latitude)))
                    bearing_lat = target_lat - driver.latitude
                    bearing_lon = target_lon - driver.longitude
                    off_km_lat = bearing_lat * km_per_deg_lat
                    off_km_lon = bearing_lon * km_per_deg_lon
                    off_norm = math.hypot(off_km_lat, off_km_lon)
                    if off_norm == 0:
                        break
                    unit_lat_km = off_km_lat / off_norm
                    unit_lon_km = off_km_lon / off_norm
                    step_lat_km = unit_lat_km * step_km
                    step_lon_km = unit_lon_km * step_km
                    step_lat_deg = step_lat_km / km_per_deg_lat
                    step_lon_deg = step_lon_km / km_per_deg_lon

                    driver.latitude += step_lat_deg
                    driver.longitude += step_lon_deg
                    driver.last_updated = datetime.utcnow()

                    await session.commit()
                    await broadcast_driver_update(driver)
                    await asyncio.sleep(UPDATE_INTERVAL_SEC)

            # Phase 1: move to pickup with traffic avoidance
            route_to_pickup = await calculate_route_with_traffic_avoidance(
                driver.latitude, driver.longitude, order.pickup_lat, order.pickup_lon
            )
            await move_toward_with_route(order.pickup_lat, order.pickup_lon, route_to_pickup)

            # Mark IN_PROGRESS (picked up)
            order = await get_order_by_id(session, order_id)
            if not order:
                return
            order.status = STATUS_IN_PROGRESS
            await session.commit()
            await broadcast_order_update(order)

            # Phase 2: move to dropoff with traffic avoidance
            route_to_dropoff = await calculate_route_with_traffic_avoidance(
                driver.latitude, driver.longitude, order.dropoff_lat, order.dropoff_lon
            )
            await move_toward_with_route(order.dropoff_lat, order.dropoff_lon, route_to_dropoff)

            # Mark delivered and free driver
            order = await get_order_by_id(session, order_id)
            driver = await get_driver_by_id(session, order.assigned_driver_id) if order else None
            if order and driver:
                order.status = STATUS_DELIVERED
                driver.status = "AVAILABLE"
                driver.last_updated = datetime.utcnow()
                await session.commit()
                await broadcast_order_update(order)
                await broadcast_driver_update(driver)
    except Exception:
        # Avoid crashing background task
        pass


# -----------------------------
# API Endpoints
# -----------------------------
@app.on_event("startup")
async def startup_event():
    await create_tables()
    await seed_drivers_if_empty()


@app.post("/api/drivers/{driver_id}/location")
async def update_driver_location(driver_id: int, lat: float, lon: float):
    """Update a driver's location (used by external simulator or tests)."""
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.id == driver_id))
        driver = result.scalar_one_or_none()

        if not driver:
            driver = Driver(
                id=driver_id,
                name=f"Driver D{driver_id}",
                latitude=lat,
                longitude=lon,
                status="AVAILABLE",
                last_updated=datetime.utcnow(),
            )
            session.add(driver)
        else:
            driver.latitude = lat
            driver.longitude = lon
            driver.last_updated = datetime.utcnow()

        await session.commit()
        await broadcast_driver_update(driver)
        return driver.to_dict()


@app.post("/api/orders")
async def create_order(pickup_lat: float, pickup_lon: float, dropoff_lat: float, dropoff_lon: float):
    """Create a new order -> broadcast -> auto-assign -> start simulation."""
    async with async_session() as session:
        # Create order
        order = Order(
            pickup_lat=pickup_lat,
            pickup_lon=pickup_lon,
            dropoff_lat=dropoff_lat,
            dropoff_lon=dropoff_lon,
            status=STATUS_PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(order)
        await session.commit()  # Commit the order first

        order_data = order.to_dict()
        await manager.broadcast(json.dumps({"type": "ORDER_CREATED", "payload": order_data}))

        # Try to assign a driver
        nearest_driver = await find_nearest_driver(pickup_lat, pickup_lon)
        if nearest_driver:
            assigned_order, assigned_driver = await assign_driver_to_order(order.id, nearest_driver.id)
            # Broadcast assignment
            assignment_data = {
                "order": assigned_order.to_dict(),
                "driver": assigned_driver.to_dict(),
            }
            await manager.broadcast(json.dumps({"type": "ORDER_ASSIGNED", "payload": assignment_data}))

            # Kick off background simulation task
            asyncio.create_task(simulate_trip(assigned_order.id))

        return order_data


@app.post("/api/traffic-jams")
async def create_traffic_jam(lat: float, lon: float, radius_km: float = TRAFFIC_JAM_RADIUS_KM, severity: float = TRAFFIC_JAM_SPEED_MULTIPLIER):
    """Create a new traffic jam at the specified location."""
    async with async_session() as session:
        now = datetime.utcnow()
        expires_at = now + timedelta(seconds=TRAFFIC_JAM_DURATION_SEC)
        
        traffic_jam = TrafficJam(
            latitude=lat,
            longitude=lon,
            radius_km=radius_km,
            severity=severity,
            created_at=now,
            expires_at=expires_at,
            is_active=1
        )
        session.add(traffic_jam)
        await session.flush()  # Get ID
        
        await session.commit()
        
        # Broadcast the new traffic jam
        await broadcast_traffic_jam_update(traffic_jam)
        
        # Schedule cleanup
        asyncio.create_task(cleanup_traffic_jam(traffic_jam.id, TRAFFIC_JAM_DURATION_SEC))
        
        return traffic_jam.to_dict()


@app.get("/api/traffic-jams")
async def get_traffic_jams():
    """Get all active traffic jams."""
    async with async_session() as session:
        result = await session.execute(
            select(TrafficJam).where(
                TrafficJam.is_active == 1,
                TrafficJam.expires_at > datetime.utcnow()
            )
        )
        traffic_jams = result.scalars().all()
        return [jam.to_dict() for jam in traffic_jams]


@app.delete("/api/traffic-jams/{jam_id}")
async def delete_traffic_jam(jam_id: int):
    """Delete a traffic jam."""
    async with async_session() as session:
        result = await session.execute(select(TrafficJam).where(TrafficJam.id == jam_id))
        traffic_jam = result.scalar_one_or_none()
        
        if not traffic_jam:
            raise HTTPException(status_code=404, detail="Traffic jam not found")
        
        traffic_jam.is_active = 0
        await session.commit()
        
        # Broadcast the removal
        await broadcast_traffic_jam_update(traffic_jam)
        
        return {"message": "Traffic jam removed"}


async def cleanup_traffic_jam(jam_id: int, delay_seconds: int):
    """Clean up a traffic jam after the specified delay."""
    await asyncio.sleep(delay_seconds)
    
    async with async_session() as session:
        result = await session.execute(select(TrafficJam).where(TrafficJam.id == jam_id))
        traffic_jam = result.scalar_one_or_none()
        
        if traffic_jam and traffic_jam.is_active == 1:
            traffic_jam.is_active = 0
            await session.commit()
            await broadcast_traffic_jam_update(traffic_jam)


@app.get("/api/state")
async def get_initial_state():
    """Get the initial state of all drivers, active orders, and traffic jams."""
    async with async_session() as session:
        result = await session.execute(select(Driver))
        drivers = [driver.to_dict() for driver in result.scalars().all()]

        result = await session.execute(select(Order).where(Order.status != STATUS_DELIVERED))
        orders = [order.to_dict() for order in result.scalars().all()]

        result = await session.execute(
            select(TrafficJam).where(
                TrafficJam.is_active == 1,
                TrafficJam.expires_at > datetime.utcnow()
            )
        )
        traffic_jams = [jam.to_dict() for jam in result.scalars().all()]

        return {"drivers": drivers, "orders": orders, "traffic_jams": traffic_jams}


@app.post("/api/admin/reset")
async def admin_reset():
    """Delete all orders and traffic jams, reset/reseed drivers, and broadcast a RESET state."""
    async with async_session() as session:
        # Delete all orders
        await session.execute(delete(Order))
        
        # Delete all traffic jams
        await session.execute(delete(TrafficJam))

        # Reset drivers
        result = await session.execute(select(Driver))
        drivers = result.scalars().all()
        now = datetime.utcnow()
        for d in drivers:
            d.status = "AVAILABLE"
            d.latitude = random.uniform(CHENNAI_LAT_MIN, CHENNAI_LAT_MAX)
            d.longitude = random.uniform(CHENNAI_LON_MIN, CHENNAI_LON_MAX)
            d.last_updated = now

        await session.commit()

        # Build new state
        result = await session.execute(select(Driver))
        drivers_out = [dr.to_dict() for dr in result.scalars().all()]
        state = {"drivers": drivers_out, "orders": [], "traffic_jams": []}

        await manager.broadcast(json.dumps({"type": "RESET", "payload": state}))
        return state


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep the connection alive (optional echo)
            data = await websocket.receive_text()
            await websocket.send_text(f"Echo: {data}")
    except Exception:
        manager.disconnect(websocket)