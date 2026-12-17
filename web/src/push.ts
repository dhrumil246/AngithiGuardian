// Phone alerts through Web Push. The service worker (public/sw.js) shows them even when the app is closed.
import { api } from './api'

function keyBytes(base64url: string) {
  const b64 = (base64url + '='.repeat((4 - (base64url.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/')
  return Uint8Array.from(atob(b64), c => c.charCodeAt(0))
}

export const pushSupported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

const sameKey = (a: ArrayBuffer | null, b: Uint8Array) => !!a && a.byteLength === b.length && new Uint8Array(a).every((x, i) => x === b[i])

/** True when this phone gets alerts. Also re-sends the subscription (the server keys it by endpoint, so
 * repeats are harmless) and drops one made with an old key, so "on" here means on at the server too. */
export async function pushEnabled(publicKey?: string) {
  if (!pushSupported() || !publicKey) return false
  const reg = await navigator.serviceWorker.getRegistration()
  const sub = await reg?.pushManager.getSubscription()
  if (!sub) return false
  if (!sameKey(sub.options.applicationServerKey, keyBytes(publicKey))) {
    await sub.unsubscribe()
    return false
  }
  try {
    await api.push(sub.toJSON())
    return true
  } catch {
    return false
  }
}

export async function enablePush(publicKey: string) {
  if (!pushSupported()) throw new Error('This browser can’t show alerts. On iPhone, add the app to the Home Screen first, then open it from there.')
  if ((await Notification.requestPermission()) !== 'granted') throw new Error('Alerts are blocked for this site. Allow notifications in the browser settings.')
  const reg = await navigator.serviceWorker.ready
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(publicKey) })
  await api.push(sub.toJSON())
}
