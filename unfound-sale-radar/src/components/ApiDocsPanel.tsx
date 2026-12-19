import { useEffect, useState } from 'react';
import { radarApi } from '../api/client';

export function ApiDocsPanel() {
  const [spec, setSpec] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    radarApi.getOpenApiSpec().then(setSpec).catch(() => null);
  }, []);

  const paths = (spec?.paths as Record<string, Record<string, { summary?: string }>>) || {};

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <section className="rounded-xl border border-white/10 bg-[#121621] p-6 lg:col-span-7">
        <h2 className="font-display text-2xl font-normal text-[#F4F1EA]">
          Sale Radar REST API Reference
        </h2>
        <p className="mt-1 text-sm text-[#A3A8B8]">
          Served directly by the standalone Python engine. Full OpenAPI 3.0 JSON available at{' '}
          <a
            href="/api/openapi.json"
            target="_blank"
            rel="noopener noreferrer"
            className="font-mono text-xs text-[#4F6DF5] hover:underline"
          >
            /api/openapi.json
          </a>
          .
        </p>

        <div className="mt-5 divide-y divide-white/8 border-t border-white/8">
          {Object.entries(paths).map(([route, methods]) =>
            Object.entries(methods).map(([method, meta]) => (
              <div key={`${method}-${route}`} className="flex items-start justify-between gap-4 py-3 text-xs">
                <div className="min-w-0">
                  <span className="mr-2 font-mono font-medium uppercase text-[#EFA026]">
                    {method}
                  </span>
                  <span className="font-mono text-[#F4F1EA]">/api{route}</span>
                </div>
                <span className="text-right text-[#A3A8B8]">{meta.summary}</span>
              </div>
            ))
          )}
        </div>
      </section>

      <section className="space-y-6 lg:col-span-5">
        <div className="rounded-xl border border-white/10 bg-[#121621] p-6">
          <h3 className="font-display text-xl font-normal text-[#F4F1EA]">
            UNFOUND Intelligence Adapter
          </h3>
          <p className="mt-2 text-xs leading-relaxed text-[#A3A8B8]">
            Sale Radar never duplicates brand discovery or image retrieval. Set{' '}
            <code className="font-mono text-[#EFA026]">UNFOUND_ADAPTER_MODE=rest</code> and{' '}
            <code className="font-mono text-[#EFA026]">UNFOUND_INTELLIGENCE_API_URL</code> to ingest verified brands and products straight from UNFOUND&apos;s main engine.
          </p>
          <pre className="mt-4 overflow-x-auto rounded-lg border border-white/8 bg-[#090B10] p-3.5 font-mono text-[11px] leading-relaxed text-[#D5D8E2]">
{`# Standalone Python Engine
python3 -m sale_radar.main --port 8000

# Query ranked active verified offers
curl "http://127.0.0.1:8000/api/offers?status=active&genuine_only=true"`}
          </pre>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#121621] p-6">
          <h3 className="font-display text-xl font-normal text-[#F4F1EA]">
            Ethical Verification Guarantees
          </h3>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-[#A3A8B8]">
            <li>· Checks robots.txt before live requests and enforces per-domain delays.</li>
            <li>· Refuses CAPTCHA, login walls, HTTP 403, and HTTP 429 without bypass.</li>
            <li>· Flags inflated MRP anchors and stale 45+ day strikethrough prices.</li>
            <li>· Redirects buyers strictly to official brand product pages.</li>
          </ul>
        </div>
      </section>
    </div>
  );
}
