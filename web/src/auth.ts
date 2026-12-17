// Cognito sign-in with amazon-cognito-identity-js v10 (SRP: the password is never sent to Cognito).
import { CognitoAuth } from 'amazon-cognito-identity-js'
import { config } from './config'

const auth = config.live ? new CognitoAuth({ userPoolId: config.userPoolId, clientId: config.clientId }) : null

export type SignInResult =
  | { status: 'ok' }
  | { status: 'newPassword'; complete: (password: string) => Promise<SignInResult> }

type Step = { isSignedIn: boolean; nextStep: { signInStep: string } }

function next(out: Step): SignInResult {
  if (out.isSignedIn || out.nextStep.signInStep === 'DONE') return { status: 'ok' }
  // Accounts made by an admin must set their own password on first sign-in.
  if (out.nextStep.signInStep === 'CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED') {
    return {
      status: 'newPassword',
      complete: async password => next(await auth!.confirmSignIn({ challengeResponse: password })),
    }
  }
  throw new Error('This account needs a step the app does not support yet. Ask your family admin.')
}

export async function signIn(email: string, password: string): Promise<SignInResult> {
  if (!auth) throw new Error('Sign-in is not configured')
  return next(await auth.signIn({ username: email, password }))
}

/** A fresh ID token (refreshed when needed); null when signed out. The ID token carries custom:house and custom:member. */
export async function idToken(): Promise<string | null> {
  if (!auth) return null
  try {
    const { tokens } = await auth.fetchAuthSession()
    return tokens?.idToken?.toString() ?? null
  } catch {
    return null
  }
}

/** The signed-in member's name in the house, from the admin-set custom:member attribute. */
export async function currentMember(): Promise<string | null> {
  if (!auth) return null
  try {
    const { tokens } = await auth.fetchAuthSession()
    return (tokens?.idToken?.payload['custom:member'] as string | undefined) ?? null
  } catch {
    return null
  }
}

export async function signOut() {
  await auth?.signOut()
}
