import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import express from 'express';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 3000);
const PYTHON_HOST = process.env.SALE_RADAR_HOST || '127.0.0.1';
const PYTHON_PORT = Number(process.env.SALE_RADAR_PORT || 8000);
const IS_PROD = process.env.NODE_ENV === 'production';

function startPythonBackend() {
  const proc = spawn(
    'python3',
    ['-m', 'sale_radar.main', '--host', PYTHON_HOST, '--port', String(PYTHON_PORT)],
    {
      cwd: __dirname,
      env: { ...process.env, PYTHONUNBUFFERED: '1' },
      stdio: ['ignore', 'pipe', 'pipe'],
    }
  );

  proc.stdout.on('data', (chunk) => {
    process.stdout.write(`[sale-radar] ${chunk}`);
  });
  proc.stderr.on('data', (chunk) => {
    process.stderr.write(`[sale-radar] ${chunk}`);
  });

  const cleanup = () => {
    if (!proc.killed) {
      proc.kill('SIGTERM');
    }
  };
  process.on('SIGINT', () => {
    cleanup();
    process.exit(0);
  });
  process.on('SIGTERM', () => {
    cleanup();
    process.exit(0);
  });
  process.on('exit', cleanup);
  return proc;
}

async function waitForPythonReady(timeoutMs = 10000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const ok = await new Promise<boolean>((resolve) => {
      const req = http.get(
        `http://${PYTHON_HOST}:${PYTHON_PORT}/api/health`,
        { timeout: 800 },
        (res) => {
          res.resume();
          resolve(res.statusCode === 200);
        }
      );
      req.on('error', () => resolve(false));
      req.on('timeout', () => {
        req.destroy();
        resolve(false);
      });
    });
    if (ok) return;
    await new Promise((r) => setTimeout(r, 200));
  }
}

async function bootstrap() {
  startPythonBackend();
  await waitForPythonReady();

  const app = express();

  // Reverse-proxy /api/* directly to the Python Sale Radar engine
  app.use('/api', (req, res) => {
    const targetPath = `/api${req.url === '/' ? '' : req.url}`;
    const proxyReq = http.request(
      {
        hostname: PYTHON_HOST,
        port: PYTHON_PORT,
        path: targetPath,
        method: req.method,
        headers: {
          ...req.headers,
          host: `${PYTHON_HOST}:${PYTHON_PORT}`,
        },
      },
      (proxyRes) => {
        res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
        proxyRes.pipe(res, { end: true });
      }
    );

    proxyReq.on('error', (err) => {
      if (!res.headersSent) {
        res.status(502).json({ error: `Sale Radar Python backend unavailable: ${err.message}` });
      }
    });

    req.pipe(proxyReq, { end: true });
  });

  if (!IS_PROD && fs.existsSync(path.join(__dirname, 'vite.config.ts'))) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`UNFOUND Sale Radar UI & Proxy listening on http://0.0.0.0:${PORT}`);
  });
}

bootstrap().catch((err) => {
  console.error('Failed to start UNFOUND Sale Radar server:', err);
  process.exit(1);
});
