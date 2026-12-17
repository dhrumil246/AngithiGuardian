// Set these in web/.env.local (see .env.example) from the SAM stack outputs.
// With any of them missing the app runs on sample data with the agarbatti demo.
const env = import.meta.env

export const config = {
  apiUrl: (env.VITE_API_URL ?? '').replace(/\/$/, ''),
  userPoolId: env.VITE_USER_POOL_ID ?? '',
  clientId: env.VITE_USER_POOL_CLIENT_ID ?? '',
  get live() {
    return Boolean(this.apiUrl && this.userPoolId && this.clientId)
  },
}

/** How often the dashboard asks for fresh readings (the device sends one every 5 s). */
export const POLL_MS = 5000
