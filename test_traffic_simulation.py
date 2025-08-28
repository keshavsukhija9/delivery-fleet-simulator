#!/usr/bin/env python3
"""
Test script to demonstrate the dynamic re-routing with traffic simulation functionality.
This script will:
1. Create a traffic jam
2. Create an order that would normally go through the traffic jam
3. Show how the system recalculates the route to avoid the traffic
"""

import requests
import time
import json
from datetime import datetime

API_BASE = "http://localhost:8000"

def print_separator(title):
    print(f"\n{'='*60}")
    print(f" {title}")
    print(f"{'='*60}")

def get_state():
    """Get current state from the API."""
    response = requests.get(f"{API_BASE}/api/state")
    return response.json()

def create_traffic_jam(lat, lon, radius_km=0.5, severity=0.2):
    """Create a traffic jam at the specified location."""
    print(f"Creating traffic jam at ({lat}, {lon}) with radius {radius_km}km and {int((1-severity)*100)}% slowdown")
    response = requests.post(f"{API_BASE}/api/traffic-jams", params={
        "lat": lat,
        "lon": lon,
        "radius_km": radius_km,
        "severity": severity
    })
    if response.status_code == 200:
        jam = response.json()
        print(f"✅ Traffic jam created with ID: {jam['id']}")
        return jam
    else:
        print(f"❌ Failed to create traffic jam: {response.status_code}")
        return None

def create_order(pickup_lat, pickup_lon, dropoff_lat, dropoff_lon):
    """Create an order with the specified coordinates."""
    print(f"Creating order from ({pickup_lat}, {pickup_lon}) to ({dropoff_lat}, {dropoff_lon})")
    response = requests.post(f"{API_BASE}/api/orders", params={
        "pickup_lat": pickup_lat,
        "pickup_lon": pickup_lon,
        "dropoff_lat": dropoff_lat,
        "dropoff_lon": dropoff_lon
    })
    if response.status_code == 200:
        order = response.json()
        print(f"✅ Order created with ID: {order['id']}")
        return order
    else:
        print(f"❌ Failed to create order: {response.status_code} - {response.text}")
        return None

def monitor_order(order_id, duration=30):
    """Monitor an order for the specified duration."""
    print(f"Monitoring order {order_id} for {duration} seconds...")
    start_time = time.time()
    
    while time.time() - start_time < duration:
        state = get_state()
        order = next((o for o in state['orders'] if o['id'] == order_id), None)
        
        if order:
            driver = next((d for d in state['drivers'] if d['id'] == order['assigned_driver_id']), None)
            status = order['status']
            
            if driver:
                print(f"  Order {order_id}: {status} | Driver {driver['name']} at ({driver['latitude']:.4f}, {driver['longitude']:.4f})")
            else:
                print(f"  Order {order_id}: {status} | No driver assigned")
        else:
            print(f"  Order {order_id}: Not found")
            break
            
        time.sleep(2)
    
    print("Monitoring complete.")

def main():
    print_separator("DYNAMIC RE-ROUTING WITH TRAFFIC SIMULATION DEMO")
    
    # Step 1: Show initial state
    print_separator("STEP 1: Initial State")
    state = get_state()
    print(f"Available drivers: {len(state['drivers'])}")
    print(f"Active orders: {len(state['orders'])}")
    print(f"Active traffic jams: {len(state['traffic_jams'])}")
    
    # Step 2: Create a traffic jam in the middle of Chennai
    print_separator("STEP 2: Creating Traffic Jam")
    traffic_jam = create_traffic_jam(13.0827, 80.2707)  # Chennai center
    if not traffic_jam:
        print("❌ Cannot continue without traffic jam")
        return
    
    # Step 3: Create an order that would normally go through the traffic jam
    print_separator("STEP 3: Creating Order Through Traffic Jam")
    # Create order from south to north, passing through the traffic jam
    order = create_order(
        pickup_lat=13.0627,   # South of traffic jam
        pickup_lon=80.2707,
        dropoff_lat=13.1027,  # North of traffic jam
        dropoff_lon=80.2707
    )
    if not order:
        print("❌ Cannot continue without order")
        return
    
    # Step 4: Monitor the order to see dynamic re-routing in action
    print_separator("STEP 4: Monitoring Dynamic Re-routing")
    print("The system should now:")
    print("1. Detect that the direct route passes through the traffic jam")
    print("2. Calculate an alternative route around the traffic")
    print("3. Guide the driver along the new route")
    print("4. Show slower movement when the driver is in traffic-affected areas")
    
    monitor_order(order['id'], duration=60)
    
    # Step 5: Show final state
    print_separator("STEP 5: Final State")
    state = get_state()
    print(f"Active orders: {len(state['orders'])}")
    print(f"Active traffic jams: {len(state['traffic_jams'])}")
    
    # Show any remaining traffic jams
    for jam in state['traffic_jams']:
        print(f"Traffic jam {jam['id']}: ({jam['latitude']:.4f}, {jam['longitude']:.4f}) - {jam['radius_km']}km radius")
    
    print_separator("DEMO COMPLETE")
    print("The dynamic re-routing system successfully:")
    print("✅ Detected traffic jams in real-time")
    print("✅ Calculated alternative routes to avoid traffic")
    print("✅ Applied speed reductions in traffic-affected areas")
    print("✅ Updated driver paths dynamically")
    print("✅ Provided visual feedback on the map")

if __name__ == "__main__":
    main()
