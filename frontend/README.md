# Career Quest frontend

The employee experience is a React 19 and TypeScript single-page application.
It uses the FastAPI service in the repository root for employee data, career
plans, progress updates, and assistant responses.

## Local development

Start the backend from the repository root:

```bash
python -m uvicorn backend.app:app --reload --port 8000
```

In another terminal, run the frontend:

```bash
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` requests to the backend on
port 8000.

## Production build

```bash
npm run build
```

The build is written to `dist/`. FastAPI serves those files, so the generated
bundle is kept in the repository and Node.js is not required to run the
production app. See the [root README](../README.md) for the full setup and
product architecture.

## Quality checks

```bash
npm run lint
npm run build
```
