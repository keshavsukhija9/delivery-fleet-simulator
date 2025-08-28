import requests
import time
import random

# Possible pickup and dropoff locations in Chennai
LOCATIONS = [
    {"name": "Chennai Central", "lat": 13.0827, "lon": 80.2707},
    {"name": "T. Nagar", "lat": 13.0423, "lon": 80.2336},
    {"name": "Adyar", "lat": 13.0068, "lon": 80.2216},
    {"name": "Thiruvanmiyur", "lat": 12.9716, "lon": 80.2081},
    {"name": "Guindy", "lat": 13.0393, "lon": 80.1958},
    {"name": "Anna Nagar", "lat": 13.0833, "lon": 80.1917},
    {"name": "Ambattur", "lat": 13.1049, "lon": 80.2074},
    {"name": "Pallikaranai", "lat": 12.9507, "lon": 80.1857},
    {"name": "Tambaram", "lat": 13.1538, "lon": 80.2246},
    {"name": "Velachery", "lat": 12.9791, "lon": 80.2144},
    {"name": "Porur", "lat": 13.0398, "lon": 80.1542},
    {"name": "Koyambedu", "lat": 13.0778, "lon": 80.1845},
]

# API endpoint
API_URL = "http://localhost:8000/api/orders"

def main():
    print("Starting order simulator...")
    print("Press Ctrl+C to stop")
    
    try:
        while True:
            # Randomly select pickup and dropoff locations
            pickup_location = random.choice(LOCATIONS)
            dropoff_location = random.choice(LOCATIONS)
            
            # Make sure pickup and dropoff are different
            while dropoff_location == pickup_location:
                dropoff_location = random.choice(LOCATIONS)
            
            # Create order
            try:
                response = requests.post(
                    API_URL,
                    params={
                        "pickup_lat": pickup_location["lat"],
                        "pickup_lon": pickup_location["lon"],
                        "dropoff_lat": dropoff_location["lat"],
                        "dropoff_lon": dropoff_location["lon"]
                    }
                )
                if response.status_code == 200:
                    order_data = response.json()
                    print(f"Created order #{order_data['id']}: {pickup_location['name']} -> {dropoff_location['name']}")
                else:
                    print(f"Failed to create order: {response.status_code}")
            except requests.exceptions.RequestException as e:
                print(f"Error creating order: {e}")
            
            # Wait before creating next order (between 10-30 seconds)
            time.sleep(random.randint(10, 30))
            
    except KeyboardInterrupt:
        print("\nStopping order simulator...")

if __name__ == "__main__":
    main()