import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/app.css'
import App from './App.tsx'
import RawMonitor from './RawMonitor'

const raw = import.meta.env.MODE === 'mq7' || import.meta.env.VITE_MQ7 === 'true'

// Phone alerts need the service worker (public/sw.js); the app itself works without it.
if (!raw && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => undefined)
  // A tapped alert on a tab the worker could not steer: it asks the page to open the screen itself.
  navigator.serviceWorker.addEventListener('message', e => {
    const url = (e.data as { open?: string } | null)?.open
    if (url && new URL(url).origin === location.origin) location.href = url
  })
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {raw ? <RawMonitor /> : <App />}
  </StrictMode>,
)
