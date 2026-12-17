# Angithi Guardian

A low-cost ESP32 device that protects families sleeping beside a coal angithi from carbon monoxide: it opens the vent, wakes the room in Hindi, alerts the rest of the house and phones family. Built for WinterHacks 2026 on AWS.

## Repository

- `web/` — family dashboard (React + Vite + TypeScript). Runs on sample data until the backend is connected.
- `backend/` — AWS SAM stack: IoT ingest, CO logic, Cognito-protected API, Step Functions call escalation, schedules. See `backend/README.md`.
- `firmware/` — ESP32 room device: CO sensor, vent, fan, heater relay, Hindi voice, AWS IoT. See `firmware/README.md`.

## Run the dashboard

```bash
cd web
npm install
npm run dev
```

Press **Run the agarbatti test** to watch a room climb from safe to danger, take over the screen, and clear once the window opens.

## Connect to your house

Without settings the dashboard shows a sample house. To use the real backend, deploy `backend/` (see its README), then copy `web/.env.example` to `web/.env.local` and fill it from the stack outputs: `ApiUrl`, `UserPoolId` and `UserPoolClientId`. Restart `npm run dev` and sign in with a user the admin created.
