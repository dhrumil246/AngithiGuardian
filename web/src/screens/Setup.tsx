import { useEffect, useState } from 'react'
import { api } from '../api'
import { config } from '../config'

type Done = { thing: string; url: string }

export function Setup({ admin, onAdded }: { admin: boolean; onAdded: () => void }) {
  const [name, setName] = useState('')
  const [sleepers, setSleepers] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState<Done | null>(null)

  // The device key exists only in this page: warn before leaving it, and free it afterwards.
  useEffect(() => {
    if (!done) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    addEventListener('beforeunload', warn)
    return () => {
      removeEventListener('beforeunload', warn)
      URL.revokeObjectURL(done.url)
    }
  }, [done])

  if (!admin) {
    return (
      <section className="screen">
        <h2 className="screen-title">Add a room</h2>
        <p className="muted">Only the family admin can add rooms. Ask them to add this one.</p>
      </section>
    )
  }

  if (done) {
    return (
      <section className="screen" aria-labelledby="setup-title">
        <div>
          <h2 id="setup-title" className="screen-title">{name} is added</h2>
          <p className="muted">The device is registered as {done.thing}. Its key is shown only once: download it now and keep it private.</p>
        </div>
        <a className="btn btn--primary btn--wide" href={done.url} download="secrets.h">Download the device key (secrets.h)</a>
        <ol className="steps">
          <li>Put secrets.h in the firmware’s include folder.</li>
          <li>Load the Hindi voice: run tools/make_voice.sh, then pio run -t uploadfs.</li>
          <li>Flash it: pio run -t upload.</li>
          <li>Plug it in by the bed. Join the AngithiGuardian-setup Wi-Fi from a phone and pick your home network.</li>
          <li>The sensor warms up for 3 minutes, then the room shows here. Run a self-test from its health page.</li>
        </ol>
        <a className="btn btn--ghost btn--wide" href="#/">Back to all rooms</a>
      </section>
    )
  }

  return (
    <section className="screen" aria-labelledby="setup-title">
      <div>
        <a className="back" href="#/">All rooms</a>
        <h2 id="setup-title" className="screen-title">Add a room</h2>
        <p className="muted">Name the room and say who sleeps there. You get the key to put on its device.</p>
      </div>
      <form
        className="form"
        onSubmit={e => {
          e.preventDefault()
          if (!config.live) return setError('This is sample data. Connect the backend to add real rooms.')
          setBusy(true)
          setError('')
          const people = sleepers.split(',').map(s => s.trim()).filter(Boolean)
          api
            .addRoom(name.trim(), people)
            .then(r => {
              setDone({ thing: r.thing, url: URL.createObjectURL(new Blob([r.secrets], { type: 'text/plain' })) })
              onAdded()
            })
            .catch(err => setError(err instanceof Error ? err.message : 'Could not add the room'))
            .finally(() => setBusy(false))
        }}
      >
        <label>
          Room name
          <input value={name} onChange={e => setName(e.target.value)} required maxLength={40} placeholder="Dadi’s room" autoComplete="off" />
        </label>
        <label>
          Who sleeps there
          <input value={sleepers} onChange={e => setSleepers(e.target.value)} placeholder="Dadi, Chotu" autoComplete="off" />
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn--primary btn--wide" type="submit" disabled={busy}>{busy ? 'Registering the device' : 'Add the room'}</button>
      </form>
    </section>
  )
}
