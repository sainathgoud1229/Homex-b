# SAACHIVYA MEDICAL web interface

The browser handles camera access, annotated replay and reviewer controls. The local FastAPI service runs inference and stores session records. Follow the [project setup guide](../README.md#run-locally) to run both together on port 8000.

## Frontend development

Start the [API in development mode](../README.md#run-locally) first. From this directory, use Node.js 24 and npm.

```bash
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the local workspace](http://127.0.0.1:5173). The upload client and live WebSocket both connect to the laptop at 127.0.0.1 on port 8000.

```bash
npm run lint
npm run build
node --experimental-strip-types --test tests/*.test.mjs
```

The single-server launcher serves the last successful build in `dist/`. Rebuild after edits. Keep footage, timing downloads and reviewer notes out of the frontend and its public assets.
