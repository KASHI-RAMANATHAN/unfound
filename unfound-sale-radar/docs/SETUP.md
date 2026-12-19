# Local Setup Instructions

## Prerequisites
- **Python 3.11+** (zero third-party pip packages required)
- **Node.js 20+** (for the standalone React + Vite frontend)

## Option A: Run Independently (Recommended for Standalone Microservice Use)

### 1. Start the Python Sale Radar Engine
```bash
python3 -m sale_radar.main --host 127.0.0.1 --port 8000
```
On first boot, the engine creates `data/sale_radar.db`, ingests the UNFOUND verified catalog adapter, verifies bundled official evidence snapshots, and listens on `http://127.0.0.1:8000`.

To run a single verification pass and exit (useful for cron/CI):
```bash
python3 -m sale_radar.main --scan-once
```

### 2. Start the Frontend Independently
```bash
npm install
npx vite --port 3000
```
Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

## Option B: Unified Full-Stack Launcher (Port 3000)
```bash
npm install
npm run dev
```
`server.ts` supervises the Python Sale Radar backend subprocess, proxies `/api/*`, and serves the frontend on port `3000`.

## Running the Test Suite
```bash
python3 -m unittest discover -s tests -v
```
