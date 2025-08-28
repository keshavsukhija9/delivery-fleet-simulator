import { useEffect, useMemo, useRef, useState } from 'react'
import './App.css'
import 'leaflet/dist/leaflet.css'
import { MapContainer, TileLayer, Marker, Popup, Polyline, CircleMarker, useMapEvents, Circle } from 'react-leaflet'
import L from 'leaflet'
import axios from 'axios'

// Fix default marker icons for Vite
import iconUrl from 'leaflet/dist/images/marker-icon.png'
import iconShadow from 'leaflet/dist/images/marker-shadow.png'

// Create custom icons for different driver statuses
const createDriverIcon = (status) => {
  const color = status === 'ON_DELIVERY' ? '#10b981' : status === 'AVAILABLE' ? '#00c1a3' : '#6b7280'
  return L.divIcon({
    className: 'driver-marker',
    html: `
      <div class="driver-marker-container" style="background-color: ${color}">
        <div class="driver-marker-inner">
          <div class="driver-marker-status ${status.toLowerCase()}"></div>
        </div>
      </div>
    `,
    iconSize: [30, 30],
    iconAnchor: [15, 15]
  })
}

L.Icon.Default.mergeOptions({ iconUrl, shadowUrl: iconShadow })

const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000')

function App() {
  const [drivers, setDrivers] = useState([])
  const [orders, setOrders] = useState([])
  const [trafficJams, setTrafficJams] = useState([])
  const [form, setForm] = useState({ pickup_lat: '', pickup_lon: '', dropoff_lat: '', dropoff_lon: '' })
  const [selectionMode, setSelectionMode] = useState('none') // 'pickup' | 'dropoff' | 'none'
  const [wsReady, setWsReady] = useState(false)
  const [creatingOnMap, setCreatingOnMap] = useState(false)
  const [pendingClick, setPendingClick] = useState(null) // { type: 'pickup'|'dropoff' }
  const [trafficJamMode, setTrafficJamMode] = useState(false)
  const wsRef = useRef(null)

  // Center map
  const center = useMemo(() => {
    if (drivers.length > 0) return [drivers[0].latitude, drivers[0].longitude]
    return [13.0827, 80.2707] // Chennai
  }, [drivers])

  // Initial state + WebSocket
  useEffect(() => {
    axios.get(`${API_BASE}/api/state`).then(res => {
      setDrivers(res.data.drivers || [])
      setOrders(res.data.orders || [])
      setTrafficJams(res.data.traffic_jams || [])
    }).catch(() => {})

    const ws = new WebSocket(`${API_BASE.replace('http', 'ws')}/ws`)
    wsRef.current = ws

    ws.onopen = () => setWsReady(true)
    ws.onclose = () => setWsReady(false)
    ws.onerror = () => setWsReady(false)

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        handleMessage(msg)
      } catch {
        // ignore non-JSON echo
      }
    }

    return () => {
      try { ws.close() } catch {}
    }
  }, [])

  function upsertDriver(updated) {
    setDrivers(prev => {
      const idx = prev.findIndex(d => d.id === updated.id)
      if (idx === -1) return [...prev, updated]
      const copy = prev.slice()
      copy[idx] = { ...prev[idx], ...updated }
      return copy
    })
  }

  function upsertOrder(updated) {
    setOrders(prev => {
      const idx = prev.findIndex(o => o.id === updated.id)
      if (idx === -1) return [...prev, updated]
      const copy = prev.slice()
      copy[idx] = { ...prev[idx], ...updated }
      return copy
    })
  }

  function upsertTrafficJam(updated) {
    setTrafficJams(prev => {
      const idx = prev.findIndex(t => t.id === updated.id)
      if (idx === -1) {
        // New traffic jam
        if (updated.is_active) {
          return [...prev, updated]
        }
        return prev
      }
      if (!updated.is_active) {
        // Remove inactive traffic jam
        return prev.filter(t => t.id !== updated.id)
      }
      // Update existing traffic jam
      const copy = prev.slice()
      copy[idx] = { ...prev[idx], ...updated }
      return copy
    })
  }

  function handleMessage(msg) {
    const { type, payload } = msg
    if (type === 'DRIVER_UPDATE') {
      upsertDriver(payload)
    } else if (type === 'ORDER_CREATED' || type === 'ORDER_UPDATED') {
      upsertOrder(payload)
    } else if (type === 'ORDER_ASSIGNED') {
      if (payload?.order) upsertOrder(payload.order)
      if (payload?.driver) upsertDriver(payload.driver)
    } else if (type === 'TRAFFIC_JAM_UPDATE') {
      upsertTrafficJam(payload)
    } else if (type === 'RESET') {
      setDrivers(payload.drivers || [])
      setOrders(payload.orders || [])
      setTrafficJams(payload.traffic_jams || [])
    }
  }

  async function submitOrder(e) {
    e.preventDefault()
    const { pickup_lat, pickup_lon, dropoff_lat, dropoff_lon } = form
    if (!pickup_lat || !pickup_lon || !dropoff_lat || !dropoff_lon) return
    try {
      await axios.post(`${API_BASE}/api/orders`, null, {
        params: {
          pickup_lat: Number(pickup_lat),
          pickup_lon: Number(pickup_lon),
          dropoff_lat: Number(dropoff_lat),
          dropoff_lon: Number(dropoff_lon),
        },
      })
      setForm({ pickup_lat: '', pickup_lon: '', dropoff_lat: '', dropoff_lon: '' })
      setSelectionMode('none')
    } catch (err) {
      console.error(err)
    }
  }

  async function createTrafficJam(lat, lon) {
    try {
      await axios.post(`${API_BASE}/api/traffic-jams`, null, {
        params: { lat, lon }
      })
    } catch (err) {
      console.error('Failed to create traffic jam:', err)
    }
  }

  function OrderRow({ order }) {
    const driver = drivers.find(d => d.id === order.assigned_driver_id)
    return (
      <div className="order-row">
        <div className="order-id">
          <div>#{order.id}</div>
          <div className={`badge ${order.status.toLowerCase()}`}>{order.status.replace('_', ' ')}</div>
        </div>
        <div className="order-locations">
          <div>
            <span className="location-label">Pickup:</span>
            <span className="location-value">{order.pickup_lat.toFixed(4)}, {order.pickup_lon.toFixed(4)}</span>
          </div>
          <div>
            <span className="location-label">Dropoff:</span>
            <span className="location-value">{order.dropoff_lat.toFixed(4)}, {order.dropoff_lon.toFixed(4)}</span>
          </div>
        </div>
        <div className="order-driver">
          <div className="driver-label">Driver</div>
          <div className="driver-name">{driver ? driver.name : '—'}</div>
        </div>
      </div>
    )
  }

  // Build overlays for each active order
  const overlays = useMemo(() => {
    const items = []
    const active = orders.filter(o => o.status !== 'DELIVERED')
    for (const o of active) {
      const assigned = drivers.find(d => d.id === o.assigned_driver_id)
      // Pickup & dropoff markers
      items.push({ 
        type: 'pickup', 
        id: `p-${o.id}`, 
        pos: [o.pickup_lat, o.pickup_lon],
        orderId: o.id
      })
      items.push({ 
        type: 'dropoff', 
        id: `d-${o.id}`, 
        pos: [o.dropoff_lat, o.dropoff_lon],
        orderId: o.id
      })

      if (assigned) {
        if (o.status === 'ASSIGNED') {
          // Driver -> Pickup (orange)
          items.push({
            type: 'line', 
            id: `dp-${o.id}`,
            positions: [
              [assigned.latitude, assigned.longitude],
              [o.pickup_lat, o.pickup_lon],
            ], 
            color: 'orange', 
            dashArray: '6 6',
            orderId: o.id
          })
          // Pickup -> Dropoff (blue)
          items.push({
            type: 'line', 
            id: `pd-${o.id}`,
            positions: [
              [o.pickup_lat, o.pickup_lon],
              [o.dropoff_lat, o.dropoff_lon],
            ], 
            color: '#3b82f6', 
            dashArray: '4 8',
            orderId: o.id
          })
        } else if (o.status === 'IN_PROGRESS') {
          // Driver -> Dropoff (green)
          items.push({
            type: 'line', 
            id: `dd-${o.id}`,
            positions: [
              [assigned.latitude, assigned.longitude],
              [o.dropoff_lat, o.dropoff_lon],
            ], 
            color: '#10b981',
            orderId: o.id
          })
        }
      } else {
        // No driver yet: show pickup->dropoff planned
        items.push({
          type: 'line', 
          id: `pd-${o.id}`,
          positions: [
            [o.pickup_lat, o.pickup_lon],
            [o.dropoff_lat, o.dropoff_lon],
          ], 
          color: '#6b7280', 
          dashArray: '2 6',
          orderId: o.id
        })
      }
    }
    return items
  }, [orders, drivers])

  function MapPicker() {
    // Click to fill the form's pickup/dropoff or do two-click quick create
    useMapEvents({
      click(e) {
        const { lat, lng } = e.latlng

        if (trafficJamMode) {
          // Create traffic jam at clicked location
          createTrafficJam(lat, lng)
          setTrafficJamMode(false)
          return
        }

        if (creatingOnMap) {
          if (!pendingClick || pendingClick.type === 'dropoff_done') {
            // First click -> pickup
            setForm(f => ({ ...f, pickup_lat: lat, pickup_lon: lng }))
            setPendingClick({ type: 'pickup_done' })
          } else if (pendingClick.type === 'pickup_done') {
            // Second click -> dropoff, then auto-submit
            const newForm = { ...form, dropoff_lat: lat, dropoff_lon: lng }
            setForm(newForm)
            setPendingClick({ type: 'dropoff_done' })
            ;(async () => {
              try {
                await axios.post(`${API_BASE}/api/orders`, null, {
                  params: {
                    pickup_lat: Number(newForm.pickup_lat),
                    pickup_lon: Number(newForm.pickup_lon),
                    dropoff_lat: Number(newForm.dropoff_lat),
                    dropoff_lon: Number(newForm.dropoff_lon),
                  },
                })
              } catch {}
              setCreatingOnMap(false)
              setPendingClick(null)
              setForm({ pickup_lat: '', pickup_lon: '', dropoff_lat: '', dropoff_lon: '' })
            })()
          }
          return
        }

        if (selectionMode !== 'none') {
          if (selectionMode === 'pickup') setForm(f => ({ ...f, pickup_lat: lat, pickup_lon: lng }))
          if (selectionMode === 'dropoff') setForm(f => ({ ...f, dropoff_lat: lat, dropoff_lon: lng }))
        }
      },
    })
    return null
  }

  // Format timestamp for display
  const formatTime = (timestamp) => {
    if (!timestamp) return '—'
    const date = new Date(timestamp)
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <div className="app">
      <header>
        <h1>Delivery Fleet Simulator</h1>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={async () => {
            try { await axios.post(`${API_BASE}/api/admin/reset`) } catch {}
          }}>Reset Demo</button>
          <button className={`btn btn-secondary ${creatingOnMap ? 'active' : ''}`} onClick={() => {
            setCreatingOnMap(v => !v)
            setPendingClick(null)
            setSelectionMode('none')
            setTrafficJamMode(false)
          }}>Two-click Create</button>
          <button className={`btn btn-warning ${trafficJamMode ? 'active' : ''}`} onClick={() => {
            setTrafficJamMode(v => !v)
            setCreatingOnMap(false)
            setPendingClick(null)
            setSelectionMode('none')
          }}>Create Traffic Jam</button>
          <div className={`conn ${wsReady ? 'ok' : 'bad'}`}>{wsReady ? 'Live' : 'Offline'}</div>
        </div>
      </header>

      <div className="layout">
        <section className="left">
          <div className="card">
            <div className="card-header">
              <h2>Create Order</h2>
            </div>
            <form className="order-form" onSubmit={submitOrder}>
              <div className="hint">Click "Pick on map" then click the map to fill coordinates.</div>
              <div className="form-grid">
                <div className="form-group">
                  <label>Pickup Latitude</label>
                  <input 
                    type="number" 
                    step="any" 
                    className="form-control"
                    value={form.pickup_lat}
                    onChange={e => setForm(f => ({ ...f, pickup_lat: e.target.value }))} 
                  />
                </div>
                <div className="form-group">
                  <label>Pickup Longitude</label>
                  <input 
                    type="number" 
                    step="any" 
                    className="form-control"
                    value={form.pickup_lon}
                    onChange={e => setForm(f => ({ ...f, pickup_lon: e.target.value }))} 
                  />
                </div>
                <div className="form-group">
                  <label>Dropoff Latitude</label>
                  <input 
                    type="number" 
                    step="any" 
                    className="form-control"
                    value={form.dropoff_lat}
                    onChange={e => setForm(f => ({ ...f, dropoff_lat: e.target.value }))} 
                  />
                </div>
                <div className="form-group">
                  <label>Dropoff Longitude</label>
                  <input 
                    type="number" 
                    step="any" 
                    className="form-control"
                    value={form.dropoff_lon}
                    onChange={e => setForm(f => ({ ...f, dropoff_lon: e.target.value }))} 
                  />
                </div>
              </div>

              <div className="pickers">
                <button 
                  type="button" 
                  className={`btn btn-secondary ${selectionMode === 'pickup' ? 'active' : ''}`}
                  onClick={() => setSelectionMode(m => m === 'pickup' ? 'none' : 'pickup')}
                >
                  Pick pickup on map
                </button>
                <button 
                  type="button" 
                  className={`btn btn-secondary ${selectionMode === 'dropoff' ? 'active' : ''}`}
                  onClick={() => setSelectionMode(m => m === 'dropoff' ? 'none' : 'dropoff')}
                >
                  Pick dropoff on map
                </button>
                <button 
                  type="button" 
                  className="btn btn-ghost"
                  onClick={() => setSelectionMode('none')}
                >
                  Done
                </button>
              </div>

              <button className="btn btn-primary" type="submit">Create Order</button>
            </form>
          </div>

          <div className="section">
            <div className="section-header">
              <h2>Active Orders</h2>
            </div>
            {orders.filter(o => o.status !== 'DELIVERED').length === 0 ? (
              <div className="muted">No active orders</div>
            ) : (
              <div className="order-list">
                {orders.filter(o => o.status !== 'DELIVERED').map(o => (
                  <OrderRow key={o.id} order={o} />
                ))}
              </div>
            )}
          </div>

          <div className="section">
            <div className="section-header">
              <h2>Traffic Jams</h2>
            </div>
            {trafficJams.length === 0 ? (
              <div className="muted">No active traffic jams</div>
            ) : (
              <div className="traffic-jam-list">
                {trafficJams.map(jam => (
                  <div key={jam.id} className="traffic-jam-row">
                    <div className="traffic-jam-info">
                      <div className="traffic-jam-location">
                        {jam.latitude.toFixed(4)}, {jam.longitude.toFixed(4)}
                      </div>
                      <div className="traffic-jam-details">
                        <span>Radius: {jam.radius_km}km</span>
                        <span>Severity: {Math.round((1 - jam.severity) * 100)}% slowdown</span>
                      </div>
                    </div>
                    <div className="traffic-jam-time">
                      {formatTime(jam.created_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="section">
            <div className="section-header">
              <h2>Fleet Status</h2>
              <div className="driver-stats">
                <span className="available-count">
                  Available: {drivers.filter(d => d.status === 'AVAILABLE').length}
                </span>
                <span className="on-delivery-count">
                  On Delivery: {drivers.filter(d => d.status === 'ON_DELIVERY').length}
                </span>
              </div>
            </div>
            {drivers.length === 0 ? (
              <div className="muted">No drivers</div>
            ) : (
              <div className="driver-list">
                {drivers.map(d => (
                  <div key={d.id} className={`driver-row ${d.status.toLowerCase()}`}>
                    <div className="driver-name">{d.name}</div>
                    <div className="driver-coords">{d.latitude.toFixed(4)}, {d.longitude.toFixed(4)}</div>
                    <div className="driver-status">
                      <span className={`status-indicator ${d.status.toLowerCase()}`}></span>
                      {d.status}
                    </div>
                    <div className="driver-last-update">
                      {formatTime(d.last_updated)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="right">
          <div className="map-container">
            <MapContainer center={center} zoom={12} style={{ height: '100%', width: '100%' }}>
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              <MapPicker />

              {drivers.map(d => (
                <Marker 
                  key={d.id} 
                  position={[d.latitude, d.longitude]}
                  icon={createDriverIcon(d.status)}
                >
                  <Popup>
                    <div className="driver-popup">
                      <div className="driver-popup-header">
                        <strong>{d.name}</strong>
                        <span className={`driver-popup-status ${d.status.toLowerCase()}`}>
                          {d.status}
                        </span>
                      </div>
                      <div className="driver-popup-details">
                        <div>Position: {d.latitude.toFixed(4)}, {d.longitude.toFixed(4)}</div>
                        <div>Last update: {formatTime(d.last_updated)}</div>
                        {d.status === 'ON_DELIVERY' && (
                          <div className="driver-popup-delivery">
                            On delivery
                          </div>
                        )}
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

              {overlays.map(o => {
                if (o.type === 'line') {
                  return (
                    <Polyline 
                      key={o.id} 
                      positions={o.positions} 
                      pathOptions={{ 
                        color: o.color, 
                        dashArray: o.dashArray,
                        weight: 4
                      }} 
                    />
                  )
                }
                if (o.type === 'pickup') {
                  return (
                    <CircleMarker 
                      key={o.id} 
                      center={o.pos} 
                      pathOptions={{ 
                        color: '#3b82f6',
                        fillColor: '#3b82f6',
                        fillOpacity: 0.8
                      }} 
                      radius={8}
                    >
                      <Popup>
                        <div className="location-popup">
                          <strong>Pickup Location</strong>
                          <div>Order #{o.orderId}</div>
                          <div>Coordinates: {o.pos[0].toFixed(4)}, {o.pos[1].toFixed(4)}</div>
                        </div>
                      </Popup>
                    </CircleMarker>
                  )
                }
                if (o.type === 'dropoff') {
                  return (
                    <CircleMarker 
                      key={o.id} 
                      center={o.pos} 
                      pathOptions={{ 
                        color: '#ef4444',
                        fillColor: '#ef4444',
                        fillOpacity: 0.8
                      }} 
                      radius={8}
                    >
                      <Popup>
                        <div className="location-popup">
                          <strong>Dropoff Location</strong>
                          <div>Order #{o.orderId}</div>
                          <div>Coordinates: {o.pos[0].toFixed(4)}, {o.pos[1].toFixed(4)}</div>
                        </div>
                      </Popup>
                    </CircleMarker>
                  )
                }
                return null
              })}

              {trafficJams.map(jam => (
                <Circle
                  key={jam.id}
                  center={[jam.latitude, jam.longitude]}
                  radius={jam.radius_km * 1000} // Convert km to meters
                  pathOptions={{
                    color: '#f59e0b',
                    fillColor: '#f59e0b',
                    fillOpacity: 0.3,
                    weight: 2
                  }}
                >
                  <Popup>
                    <div className="traffic-jam-popup">
                      <strong>Traffic Jam #{jam.id}</strong>
                      <div>Radius: {jam.radius_km}km</div>
                      <div>Speed reduction: {Math.round((1 - jam.severity) * 100)}%</div>
                      <div>Created: {formatTime(jam.created_at)}</div>
                    </div>
                  </Popup>
                </Circle>
              ))}
            </MapContainer>
          </div>
        </section>
      </div>
    </div>
  )
}

export default App