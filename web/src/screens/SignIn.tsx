import { useState, type FormEvent } from 'react'
import { signIn, type SignInResult } from '../auth'

type Pending = Extract<SignInResult, { status: 'newPassword' }>

const message = (e: unknown) => {
  const text = e instanceof Error ? e.message : String(e)
  if (/Incorrect username or password|User does not exist/i.test(text)) return 'That email and password don’t match. Check both and try again.'
  if (/Password does not conform/i.test(text)) return 'Use at least 8 characters with a number, a capital and a symbol.'
  if (/Failed to fetch|Network/i.test(text)) return 'No internet connection. The devices keep protecting every room on their own.'
  return text
}

export function SignIn({ onSignedIn }: { onSignedIn: () => void }) {
  const [pending, setPending] = useState<Pending | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setBusy(true)
    setError('')
    try {
      const result = pending
        ? await pending.complete(String(form.get('newPassword')))
        : await signIn(String(form.get('email')).trim(), String(form.get('password')))
      if (result.status === 'ok') onSignedIn()
      else setPending(result)
    } catch (err) {
      setError(message(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="screen signin" aria-labelledby="signin-title">
      <h2 id="signin-title" className="screen-title">{pending ? 'Choose your password' : 'Sign in to your house'}</h2>
      <p className="muted">
        {pending
          ? 'This is your first sign-in. Pick a password only you know.'
          : 'Use the email your family admin added you with.'}
      </p>
      <form className="form" onSubmit={submit} noValidate={false}>
        {pending ? (
          <label>
            New password
            <input name="newPassword" type="password" autoComplete="new-password" minLength={8} required />
          </label>
        ) : (
          <>
            <label>
              Email
              <input name="email" type="email" autoComplete="username" inputMode="email" required />
            </label>
            <label>
              Password
              <input name="password" type="password" autoComplete="current-password" required />
            </label>
          </>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn--primary btn--wide" type="submit" disabled={busy}>
          {busy ? 'Signing in' : pending ? 'Save and sign in' : 'Sign in'}
        </button>
      </form>
    </section>
  )
}
