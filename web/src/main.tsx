import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/app.css'
import App from './App.tsx'

// Phone alerts need the service worker (public/sw.js); the app itself works without it.
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => undefined)
  // A tapped alert on a tab the worker could not steer: it asks the page to open the screen itself.
  navigator.serviceWorker.addEventListener('message', e => {
    const url = (e.data as { open?: string } | null)?.open
    if (url && new URL(url).origin === location.origin) location.href = url
  })
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
