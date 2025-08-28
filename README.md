# 🚚 Delivery Fleet Simulator with Dynamic Re-routing

A real-time delivery fleet simulation system that demonstrates intelligent route optimization with live traffic simulation. This project showcases the core functionality of modern navigation systems like Google Maps or Waze by continuously monitoring traffic conditions and automatically recalculating optimal routes to avoid delays.

## 🌟 Key Features

### 🚦 Smart Traffic Management
- **Real-time Traffic Detection**: System continuously monitors for traffic jams and road conditions
- **Dynamic Route Recalculation**: Automatically finds alternative routes when traffic is detected
- **Interactive Traffic Simulation**: Click-to-create traffic jams for testing and demonstration
- **Visual Traffic Indicators**: Orange circles on the map show traffic-affected areas
- **Speed Impact Modeling**: Realistic speed reduction (20% of normal) in traffic zones

### 🎯 Fleet Management
- **Live Driver Tracking**: Real-time GPS simulation of delivery drivers across Chennai
- **Intelligent Assignment**: Automatic assignment of nearest available drivers to new orders
- **Order Lifecycle Management**: Complete tracking from order creation to delivery
- **WebSocket Integration**: Real-time updates across all connected clients

### 🗺️ Interactive Mapping
- **Leaflet.js Integration**: Interactive maps with custom markers and overlays
- **Two-click Order Creation**: Quick order placement with map interaction
- **Visual Route Display**: See driver paths and route changes in real-time
- **Geographic Accuracy**: Uses Haversine distance calculations for precise positioning

## 🛠️ Technology Stack

### Backend Architecture
- **FastAPI**: High-performance async web framework with automatic API documentation
- **SQLAlchemy**: Modern ORM with async support for database operations
- **SQLite**: Lightweight, embedded database for development and testing
- **WebSockets**: Real-time bidirectional communication
- **Python 3.10+**: Modern Python with full async/await support

### Frontend Stack
- **React 19**: Latest React with hooks and concurrent features
- **Vite**: Lightning-fast development server and build tool
- **Leaflet.js**: Open-source interactive mapping library
- **Axios**: Promise-based HTTP client for API communication

### Core Algorithms
- **Haversine Distance**: Accurate geographic distance calculations
- **Bearing Calculation**: Directional navigation for precise route planning
- **Waypoint Optimization**: Intelligent perpendicular route calculation around obstacles
- **Real-time Simulation**: Continuous position updates with traffic impact modeling

## 🚀 Quick Start

### Prerequisites
```bash
# Required software
Python 3.10+
Node.js 18+
npm or yarn
```

### Installation & Setup

1. **Clone the repository**
```bash
git clone https://github.com/yourusername/delivery-fleet-simulator.git
cd delivery-fleet-simulator
```

2. **Backend Setup**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

3. **Frontend Setup**
```bash
cd frontend
npm install
npm run dev
```

4. **Access the Application**
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

### Docker Deployment (Alternative)
```bash
docker-compose up --build
```

## 🎮 How to Use

### Basic Operations
1. **Create Orders**: Use the coordinate form or enable "Two-click Create" mode
2. **Monitor Fleet**: Watch real-time driver movements and assignments
3. **Track Deliveries**: View order status progression from creation to delivery

### Traffic Simulation Demo
1. Click **"Create Traffic Jam"** button
2. Click anywhere on the map to place a traffic jam (orange circle appears)
3. Create an order that would normally pass through the traffic area
4. Watch the driver automatically take an alternative route around the traffic
5. Observe slower movement when drivers are in traffic-affected zones

### Advanced Features
- **Multiple Traffic Scenarios**: Create complex traffic patterns for testing
- **Real-time Broadcasting**: All changes are instantly visible to all connected users
- **Automatic Cleanup**: Traffic jams expire after 5 minutes
- **Demo Reset**: Reset entire simulation state with one click

## 📊 API Documentation

### Core Endpoints
- `GET /api/state` - Retrieve current system state (drivers, orders, traffic)
- `POST /api/orders` - Create new delivery order
- `POST /api/drivers/{id}/location` - Update driver position

### Traffic Management
- `POST /api/traffic-jams` - Create traffic jam at coordinates
- `GET /api/traffic-jams` - List all active traffic jams
- `DELETE /api/traffic-jams/{id}` - Remove specific traffic jam

### Administration
- `POST /api/admin/reset` - Reset entire simulation state

## 🔧 Configuration

### Traffic Simulation Parameters
```python
TRAFFIC_JAM_RADIUS_KM = 0.5        # Radius of traffic jam effect
TRAFFIC_JAM_SPEED_MULTIPLIER = 0.2  # Speed reduction (20% of normal)
TRAFFIC_JAM_DURATION_SEC = 300      # Traffic jam duration (5 minutes)
```

### Driver Simulation Settings
```python
SPEED_KMH = 30.0                    # Normal driver speed
UPDATE_INTERVAL_SEC = 1.0           # Position update frequency
ARRIVAL_THRESHOLD_KM = 0.1          # Distance considered "arrived"
```

## 🎯 Real-World Applications

### Industry Use Cases
- **Food Delivery**: Optimize delivery routes for restaurants and cloud kitchens
- **E-commerce**: Last-mile delivery optimization for online retailers
- **Ride-sharing**: Dynamic route optimization for ride-hailing services
- **Logistics**: Fleet management with traffic-aware routing

### Educational Value
- **Computer Science**: Algorithm implementation and optimization techniques
- **Geographic Information Systems**: Spatial data processing and analysis
- **Real-time Systems**: WebSocket communication and state management
- **Software Architecture**: Microservices design and API development

## 🧪 Testing

Run the comprehensive traffic simulation test:
```bash
python test_traffic_simulation.py
```

This automated test demonstrates:
- Traffic jam creation in Chennai city center
- Order placement that intersects with traffic
- Real-time driver movement and route adaptation
- Dynamic re-routing functionality

## 🔮 Future Enhancements

### Planned Features
- **Multi-level Traffic**: Different severity levels and traffic types
- **Weather Integration**: Weather-based route optimization
- **Machine Learning**: Predictive traffic modeling and demand forecasting
- **Mobile Application**: Native iOS/Android apps
- **Analytics Dashboard**: Performance metrics and business insights

### Technical Roadmap
- **Redis Integration**: Caching and pub/sub for horizontal scaling
- **PostgreSQL**: Production-ready database with PostGIS for geospatial queries
- **Kubernetes**: Container orchestration for cloud deployment
- **CI/CD Pipeline**: Automated testing, building, and deployment

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Leaflet.js** - Excellent open-source mapping library
- **FastAPI** - Modern, fast web framework for building APIs
- **React** - Powerful library for building user interfaces
- **OpenStreetMap** - Free, editable map data for the world

---

**Experience the future of intelligent fleet management with real-time traffic-aware routing!** 🚚🗺️🚦

## 📈 Project Stats

![GitHub stars](https://img.shields.io/github/stars/yourusername/delivery-fleet-simulator)
![GitHub forks](https://img.shields.io/github/forks/yourusername/delivery-fleet-simulator)
![GitHub issues](https://img.shields.io/github/issues/yourusername/delivery-fleet-simulator)
![GitHub license](https://img.shields.io/github/license/yourusername/delivery-fleet-simulator)

## 🔗 Links

- [Live Demo](https://your-demo-url.com)
- [API Documentation](https://your-api-docs.com)
- [Project Wiki](https://github.com/yourusername/delivery-fleet-simulator/wiki)
- [Issue Tracker](https://github.com/yourusername/delivery-fleet-simulator/issues)