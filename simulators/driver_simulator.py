import requests
import time
import random
import math

# Initial driver data - starting positions in Chennai
DRIVERS = [
    {"id": 1, "lat": 13.0827, "lon": 80.2707},  # Chennai city center
    {"id": 2, "lat": 13.0674, "lon": 80.2376},  # Chennai central
    {"id": 3, "lat": 13.0423, "lon": 80.2336},  # T. Nagar
    {"id": 4, "lat": 13.0068, "lon": 80.2216},  # Adyar
    {"id": 5, "lat": 12.9716, "lon": 80.2081},  # Thiruvanmiyur
    {"id": 6, "lat": 13.0393, "lon": 80.1958},  # Guindy
    {"id": 7, "lat": 13.0833, "lon": 80.1917},  # Anna Nagar
    {"id": 8, "lat": 13.1049, "lon": 80.2074},  # Ambattur
    {"id": 9, "lat": 12.9507, "lon": 80.1857},  # Pallikaranai
    {"id": 10, "lat": 13.1538, "lon": 80.2246}, # Tambaram
]

# API endpoint
API_URL = "http://localhost:8000/api/drivers"

def simulate_driver_movement(driver):
    """Simulate realistic driver movement."""
    # Add small random changes to position
    lat_change = random.uniform(-0.001, 0.001)
    lon_change = random.uniform(-0.001, 0.001)
    
    # Update driver position
    driver["lat"] += lat_change
    driver["lon"] += lon_change
    
    # Keep drivers within Chennai bounds (approximate)
    driver["lat"] = max(12.8, min(13.2, driver["lat"]))
    driver["lon"] = max(80.1, min(80.3, driver["lon"]))
    
    return driver

def main():
    print("Starting driver simulator...")
    print("Press Ctrl+C to stop")
    
    try:
        while True:
            for driver in DRIVERS:
                # Simulate movement
                updated_driver = simulate_driver_movement(driver)
                
                # Send update to backend
                try:
                    response = requests.post(
                        f"{API_URL}/{driver['id']}/location",
                        params={
                            "lat": updated_driver["lat"],
                            "lon": updated_driver["lon"]
                        }
                    )
                    if response.status_code == 200:
                        print(f"Updated driver {driver['id']} position: {updated_driver['lat']}, {updated_driver['lon']}")
                    else:
                        print(f"Failed to update driver {driver['id']}: {response.status_code}")
                except requests.exceptions.RequestException as e:
                    print(f"Error updating driver {driver['id']}: {e}")
            
            # Wait before next update
            time.sleep(5)
            
    except KeyboardInterrupt:
        print("\nStopping driver simulator...")

if __name__ == "__main__":
    main()