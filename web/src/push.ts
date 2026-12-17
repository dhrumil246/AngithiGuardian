// Phone alerts through Web Push. The service worker (public/sw.js) shows them even when the app is closed.
import { api } from './api'

function keyBytes(base64url: string) {
  const b64 = (base64url + '='.repeat((4 - (base64url.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/')
  return Uint8Array.from(atob(b64), c => c.charCodeAt(0))
}

export const pushSupported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

export async function pushEnabled() {
  if (!pushSupported()) return false
  const reg = await navigator.serviceWorker.getRegistration()
  return Boolean(await reg?.pushManager.getSubscription())
}

export async function enablePush(publicKey: string) {
  if (!pushSupported()) throw new Error('This browser can’t show alerts. On iPhone, add the app to the Home Screen first, then open it from there.')
  if ((await Notification.requestPermission()) !== 'granted') throw new Error('Alerts are blocked for this site. Allow notifications in the browser settings.')
  const reg = await navigator.serviceWorker.ready
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(publicKey) })
  await api.push(sub.toJSON())
}
