import { useEffect, useState } from 'react'
import { apiGet } from './api/client'
import './App.css'

interface Device {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
  location?: string | null
}

interface Alert {
  device_id: string
  message: string
  timestamp: string
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([
      apiGet<Device[]>('/devices'),
      apiGet<Alert[]>('/alerts'),
    ]).then(([deviceData, alertData]) => {
      setDevices(deviceData)
      setAlerts(alertData)
    }).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : 'Unable to reach NetPulse')
    })
  }, [])

  return (
    <main className="dashboard">
      <header>
        <div>
          <p className="eyebrow">NetPulse</p>
          <h1>Network Monitor</h1>
        </div>
        <span className="health">FastAPI backend</span>
      </header>

      {error && <p className="error">{error}</p>}

      <section>
        <div className="section-heading">
          <h2>Devices</h2>
          <span>{devices.length} total</span>
        </div>
        {devices.length === 0 ? (
          <p className="empty">No devices registered.</p>
        ) : (
          <div className="device-grid">
            {devices.map((device) => (
              <article className="device" key={device.device_id}>
                <div>
                  <strong>{device.name}</strong>
                  <span>{device.device_id}</span>
                </div>
                <dl>
                  <dt>Type</dt><dd>{device.device_type}</dd>
                  <dt>IP</dt><dd>{device.ip_address}</dd>
                  <dt>Status</dt>
                  <dd><span className={`status ${device.status}`}>{device.status}</span></dd>
                </dl>
              </article>
            ))}
          </div>
        )}
      </section>

      <section>
        <div className="section-heading">
          <h2>Recent alerts</h2>
          <span>{alerts.length} total</span>
        </div>
        {alerts.length === 0 ? (
          <p className="empty">No alerts recorded.</p>
        ) : (
          <ul className="alerts">
            {alerts.map((alert, index) => (
              <li key={`${alert.device_id}-${alert.timestamp}-${index}`}>
                <strong>{alert.device_id}</strong>
                <span>{alert.message}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}

export default App
