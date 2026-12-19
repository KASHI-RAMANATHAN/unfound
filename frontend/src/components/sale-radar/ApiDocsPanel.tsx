interface ApiDocsPanelProps {
  isMock?: boolean;
  isAdmin?: boolean;
}

const PUBLIC_ENDPOINTS = [
  {
    method: 'GET',
    path: '/api/v1/sale-radar/health',
    summary: 'Service status, active mode and upstream state.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/offers',
    summary: 'Offers with status, category, brand, search, flag, sort and limit filters.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/offers/{offer_id}',
    summary: 'Offer detail plus canonical UNFOUND image match fields.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/offers/{offer_id}/history',
    summary: 'Historical price observations, median and minimum.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/summary',
    summary: 'Aggregate verified, flagged, expired and savings counts.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/map-ready',
    summary: 'Location-ready city clusters; clusters without coordinates are omitted.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/brands',
    summary: 'Tracked brands and their active verified counts.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/categories',
    summary: 'Category totals and active counts.',
  },
];

const ADMIN_ENDPOINTS = [
  {
    method: 'POST',
    path: '/api/v1/sale-radar/scans/plan',
    summary: 'Preview the exact bounded scan scope. Makes no outbound request.',
  },
  {
    method: 'POST',
    path: '/api/v1/sale-radar/scans/run',
    summary: 'Run a confirmation-gated bounded verification scan. Requires an authenticated admin or moderator session.',
  },
  {
    method: 'POST',
    path: '/api/v1/sale-radar/offers/{offer_id}/verify',
    summary: 'Re-verify one tracked offer. Requires an editor session.',
  },
  {
    method: 'GET',
    path: '/api/v1/sale-radar/evidence/{filename}',
    summary: 'Read a verified evidence snapshot through the backend. Requires an editor session.',
  },
  {
    method: 'POST',
    path: '/api/v1/sale-radar/inspect-url',
    summary: 'Inspect one official http(s) product URL. Demo snapshot presets work in mock mode only. Requires an editor session.',
  },
];

export function ApiDocsPanel({ isMock = false, isAdmin = false }: ApiDocsPanelProps) {
  return (
    <div className="sr-api-view">
      <div className="sr-api-grid">
        <section className="sr-panel sr-api-panel">
          <div className="sr-panel-head">
            <div>
              <span className="index-tag accent">UNFOUND PROXY CONTRACT</span>
              <h2>Sale Radar REST API</h2>
            </div>
            {isMock && <span className="sr-tag sr-tag-demo">Mock mode</span>}
          </div>
          <p className="sr-panel-copy">
            The frontend talks only to UNFOUND&apos;s versioned proxy. Public reads are open; scan and inspection
            actions send the editor&apos;s bearer session and are authorized again by the backend.
          </p>

          <div className="sr-api-list">
            {PUBLIC_ENDPOINTS.map((endpoint) => (
              <div key={`${endpoint.method}-${endpoint.path}`} className="sr-api-row">
                <span className="sr-api-method">{endpoint.method}</span>
                <code>{endpoint.path}</code>
                <span className="sr-api-auth">Public</span>
                <p>{endpoint.summary}</p>
              </div>
            ))}
            {ADMIN_ENDPOINTS.map((endpoint) => (
              <div key={`${endpoint.method}-${endpoint.path}`} className="sr-api-row">
                <span className="sr-api-method sr-api-method-admin">{endpoint.method}</span>
                <code>{endpoint.path}</code>
                <span className="sr-api-auth sr-api-auth-admin">Editor</span>
                <p>{endpoint.summary}</p>
              </div>
            ))}
          </div>

          <div className="sr-api-callout">
            <strong>Editor-only actions:</strong> single-offer re-verification and evidence snapshots are proxied
            through authenticated UNFOUND backend routes. Scans are bounded and require explicit confirmation of
            the exact product scope. The standalone OpenAPI document is not proxied. Demo snapshot presets are
            disabled in live mode.
          </div>
        </section>

        <div className="sr-api-side">
          <section className="sr-panel sr-api-panel">
            <span className="index-tag accent">DATA INTEGRITY</span>
            <h3>Canonical imagery only</h3>
            <p>
              An offer image renders only when its <code>product_id</code> matches a canonical UNFOUND product and
              the Image Engine has a displayable, approved asset. The backend exposes{' '}
              <code>image_available</code>, <code>product_image</code> and <code>image_match</code>; bundled demo
              images are cleared and never shown as catalogue photography.
            </p>
          </section>

          <section className="sr-panel sr-api-panel">
            <span className="index-tag accent">MODES</span>
            <h3>Mock, live and auto fallback</h3>
            <ul className="sr-api-bullets">
              <li>
                <b>mock</b> — offline bundled demonstration fixtures and snapshots. Clearly labelled as demo data
                throughout the interface.
              </li>
              <li>
                <b>live</b> — offers come from the standalone Sale Radar service over the UNFOUND proxy.
              </li>
              <li>
                <b>auto</b> — tries live first and falls back to mock with a <code>warning</code> when the service
                is unreachable.
              </li>
              <li>
                <b>disabled</b> — returns empty public payloads; scan and inspect errors are surfaced honestly.
              </li>
            </ul>
          </section>

          <section className="sr-panel sr-api-panel">
            <span className="index-tag accent">VERIFICATION ETHICS</span>
            <h3>Respectful fetching</h3>
            <ul className="sr-api-bullets">
              <li>Checks robots.txt before live requests and enforces per-domain delays.</li>
              <li>Refuses CAPTCHA, login walls, HTTP 403 and HTTP 429 without bypass.</li>
              <li>Flags inflated compare-at anchors and stale strikethrough prices.</li>
              <li>Links buyers only to the backend&apos;s official brand product URL.</li>
            </ul>
          </section>

          <section className="sr-panel sr-api-panel">
            <span className="index-tag accent">SESSION</span>
            <h3>{isAdmin ? 'Editor session active' : 'Public session'}</h3>
            <p>
              {isAdmin
                ? 'You can run full verification scans and inspect official URLs from this page.'
                : 'Sign in with an admin or moderator account to run scans or inspect official URLs.'}
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
