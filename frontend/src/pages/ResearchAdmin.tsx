import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { ArrowRight, ArrowUpRight, Check, RefreshCw, X } from 'lucide-react';
import {
  evaluateIntelligenceBatch,
  evaluateIntelligenceBrand,
  getAdminAuditLogs,
  getIntelligenceCandidate,
  getIntelligenceCandidates,
  getIntelligenceRuns,
  getIntelligenceSources,
  getIntelligenceStats,
  patchIntelligenceCandidate,
  publishIntelligenceCandidate,
  researchIntelligenceBatch,
  researchIntelligenceBrand,
  researchIntelligenceUrl,
  reviewAdminSubmission,
  reviewIntelligenceCandidate,
  runImageBackfill,
  runIntelligenceDiscovery,
  safeExternalUrl,
  setAdminEntityStatus,
  setIntelligenceSourceEnabled,
  listAdminSubmissions,
  type AdminSubmission,
  type AuditLogOut,
  type IntelligenceCandidate,
  type IntelligenceDossier,
  type IntelligenceRun,
  type IntelligenceSource,
  type IntelligenceStats,
  type MeOut,
} from '@/lib/api';

const STATUSES = ['ALL', 'DISCOVERED', 'RESEARCHED', 'EVALUATED', 'NEEDS_REVIEW', 'APPROVED', 'REJECTED', 'RESEARCHABLE_AGAIN'];

type Notice = { kind: 'ok' | 'error'; text: string } | null;

function Badge({ children, tone }: { children: ReactNode; tone?: 'ok' | 'warn' | 'bad' | 'muted' }) {
  return <span className={`admin-badge${tone ? ` tone-${tone}` : ''}`}>{children}</span>;
}

function statusTone(status: string): 'ok' | 'warn' | 'bad' | 'muted' {
  if (status === 'APPROVED') return 'ok';
  if (status === 'REJECTED') return 'bad';
  if (status === 'NEEDS_REVIEW' || status === 'RESEARCHABLE_AGAIN') return 'warn';
  return 'muted';
}

function scoreLabel(value: number | null | undefined) {
  return value == null ? '—' : value.toFixed(1);
}

function runSummary(result: unknown): string {
  if (result == null) return '—';
  if (typeof result === 'object' && !Array.isArray(result)) {
    const row = result as Record<string, unknown>;
    if (typeof row.brand_slug === 'string') {
      const skipped = Array.isArray(row.products_skipped) ? row.products_skipped.length : 0;
      return `${row.brand_slug}: ${row.products_published ?? 0} products published, ${row.evidence_added ?? 0} evidence added, ${skipped} engine rows skipped`;
    }
    const parts = Object.entries(row)
      .filter(([, value]) => ['number', 'string', 'boolean'].includes(typeof value))
      .map(([key, value]) => `${key.replace(/_/g, ' ')}=${String(value)}`);
    if (parts.length > 0) return parts.join(' · ');
  }
  return JSON.stringify(result).slice(0, 240);
}

function priceLabel(price: number | null, currency: string | null) {
  if (price == null) return '—';
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: currency || 'INR', maximumFractionDigits: 0 }).format(price);
  } catch {
    return `${currency ?? ''} ${price.toLocaleString('en-IN')}`;
  }
}

function looksLikeJunkTitle(name: string | null | undefined): boolean {
  if (!name) return false;
  const text = name.trim();
  if (!text) return true;
  if (/^\d+(\.\d+)?(\s*[x×]\s*\d+(\.\d+)?)*(\s*(cm|mm|in|inch))?$/i.test(text)) return true;
  if (/^(\d+\s*%\s*off|sold out|out of stock|add to (bag|cart|wishlist)|buy now|shop now|next|previous|bestseller|new arrival|quick view|view all)$/i.test(text)) return true;
  if (/follow us|free shipping|limited time|sign up|subscribe/i.test(text)) return true;
  return false;
}

export default function ResearchAdminPage({ user, onNavigate }: { user: MeOut | null; onNavigate: (path: string) => void }) {
  const allowed = user?.role === 'admin' || user?.role === 'moderator';
  const [stats, setStats] = useState<IntelligenceStats | null>(null);
  const [sources, setSources] = useState<IntelligenceSource[]>([]);
  const [candidates, setCandidates] = useState<IntelligenceCandidate[]>([]);
  const [runs, setRuns] = useState<IntelligenceRun[]>([]);
  const [status, setStatus] = useState('ALL');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [dossier, setDossier] = useState<IntelligenceDossier | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const [urlForm, setUrlForm] = useState({ url: '', brand_name: '', category: '' });
  const [edit, setEdit] = useState({ name: '', official_website: '', category: '', subcategory: '', location: '', description: '', brand_story: '' });
  const [submissions, setSubmissions] = useState<AdminSubmission[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogOut[]>([]);
  const [opsNotice, setOpsNotice] = useState<Notice>(null);
  const [lifecycle, setLifecycle] = useState({ entity: 'brands' as 'brands' | 'products' | 'events', id: '', status: 'published', notes: '' });

  const loadOverview = async () => {
    const [nextStats, nextSources, nextRuns] = await Promise.all([getIntelligenceStats(), getIntelligenceSources(), getIntelligenceRuns(40)]);
    setStats(nextStats);
    setSources(nextSources);
    setRuns(nextRuns);
  };

  const loadCandidates = async (nextStatus = status) => {
    const rows = await getIntelligenceCandidates({ status: nextStatus === 'ALL' ? undefined : nextStatus, limit: 200 });
    setCandidates(rows);
    if (selectedId && !rows.some((row) => row.id === selectedId)) {
      setSelectedId(null);
      setDossier(null);
    }
  };

  const loadOperations = async () => {
    const [nextSubmissions, nextAudit] = await Promise.all([
      listAdminSubmissions(),
      getAdminAuditLogs(40).catch(() => [] as AuditLogOut[]),
    ]);
    setSubmissions(nextSubmissions);
    setAuditLogs(nextAudit);
  };

  const openCandidate = async (id: string) => {
    setSelectedId(id);
    setBusy('dossier');
    setNotice(null);
    try {
      const next = await getIntelligenceCandidate(id);
      setDossier(next);
      setEdit({
        name: next.brand.name ?? '',
        official_website: next.brand.official_website ?? '',
        category: next.brand.category ?? '',
        subcategory: next.brand.subcategory ?? '',
        location: next.brand.location ?? '',
        description: next.brand.description ?? '',
        brand_story: next.brand.brand_story ?? '',
      });
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not open dossier' });
      setDossier(null);
    } finally {
      setBusy(null);
    }
  };

  useEffect(() => {
    if (!allowed) return;
    void (async () => {
      try {
        await Promise.all([loadOverview(), loadCandidates('ALL'), loadOperations()]);
      } catch (err) {
        setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not reach the intelligence API' });
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allowed]);

  const runAction = async (label: string, action: () => Promise<unknown>, message: (result: unknown) => string) => {
    setBusy(label);
    setNotice(null);
    try {
      const result = await action();
      setNotice({ kind: 'ok', text: message(result) });
      await Promise.all([loadOverview(), loadCandidates()]);
      if (selectedId) await openCandidate(selectedId);
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : `${label} failed` });
    } finally {
      setBusy(null);
    }
  };

  if (!allowed) {
    return (
      <main className="page-shell inner-page">
        <div className="empty-state">
          <span className="index-tag accent">ADMIN ONLY</span>
          <p>The research console is restricted to UNFOUND editors. Sign in with an admin or moderator account.</p>
          <button className="text-link" onClick={() => onNavigate('/auth')}>Go to sign in <ArrowRight size={15} /></button>
        </div>
      </main>
    );
  }

  const runOpsAction = async (label: string, action: () => Promise<unknown>, message: (result: unknown) => string) => {
    setBusy(label);
    setOpsNotice(null);
    try {
      const result = await action();
      setOpsNotice({ kind: 'ok', text: message(result) });
      await loadOperations();
    } catch (err) {
      setOpsNotice({ kind: 'error', text: err instanceof Error ? err.message : `${label} failed` });
    } finally {
      setBusy(null);
    }
  };

  const pendingLabel = busy ? `${busy}…` : '';

  return (
    <main className="page-shell inner-page admin-page">
      <div className="page-intro">
        <div className="intro-index"><span className="index-tag accent">09</span></div>
        <div className="intro-copy">
          <span className="index-tag">RESEARCH DESK / INTELLIGENCE ENGINE</span>
          <h1>Research, review, then publish.</h1>
          <p>Discovery and research write to the engine’s private store. Nothing reaches the public archive until an editor approves and publishes it here.</p>
        </div>
      </div>

      {notice && (
        <p className={notice.kind === 'ok' ? 'admin-notice' : 'form-error'} role={notice.kind === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}

      {stats && (
        <section className="admin-stats">
          {[
            ['Brands', stats.total_brands],
            ['Products', stats.total_products],
            ['Images', stats.total_images],
            ['Evidence', stats.total_evidence],
            ['Evaluations', stats.total_evaluations],
            ['Reviews', stats.total_reviews],
            ['Sources on', `${stats.enabled_sources}/${stats.total_sources}`],
          ].map(([label, value]) => (
            <div key={String(label)}><span>{label}</span><b>{String(value)}</b></div>
          ))}
        </section>
      )}

      {stats && (
        <div className="filter-line">
          {Object.entries(stats.brands_by_status).map(([key, value]) => (
            <button key={key} className={status === key ? 'filter-active' : ''} onClick={() => { setStatus(key); void loadCandidates(key); }}>
              {key.replace(/_/g, ' ').toLowerCase()} <b>{value}</b>
            </button>
          ))}
          <button className={status === 'ALL' ? 'filter-active' : ''} onClick={() => { setStatus('ALL'); void loadCandidates('ALL'); }}>all <b>{stats.total_brands}</b></button>
        </div>
      )}

      <section className="admin-actions">
        <button className="solid-button" disabled={!!busy} onClick={() => runAction('discovery', () => runIntelligenceDiscovery(20), (r) => {
          const result = r as { candidates_found?: number; new_brands_saved?: number; sources_checked?: number };
          return `Discovery finished: ${result.sources_checked ?? 0} sources checked, ${result.candidates_found ?? 0} candidates found, ${result.new_brands_saved ?? 0} new brands saved.`;
        })}>{busy === 'discovery' ? 'Discovering…' : 'Run discovery'} <ArrowUpRight size={14} /></button>
        <button className="text-link" disabled={!!busy} onClick={() => runAction('research', () => researchIntelligenceBatch(3), (r) => {
          const result = r as { researched?: number };
          return `Research batch complete: ${result.researched ?? 0} brands researched.`;
        })}>{busy === 'research' ? 'Researching…' : 'Research next 3 pending'}</button>
        <button className="text-link" disabled={!!busy} onClick={() => runAction('evaluate', () => evaluateIntelligenceBatch(false), (r) => {
          const result = r as { evaluated?: number };
          return `Deterministic evaluation complete: ${result.evaluated ?? 0} candidates scored (no AI).`;
        })}>{busy === 'evaluate' ? 'Evaluating…' : 'Evaluate researched (no AI)'}</button>
        <button className="text-link" disabled={!!busy} onClick={() => { void loadOverview(); void loadCandidates(); }}>
          <RefreshCw size={14} /> Refresh
        </button>
      </section>

      <form className="submission-form admin-url-form" onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (!urlForm.url.trim()) return;
        void runAction('research-url', () => researchIntelligenceUrl({
          url: urlForm.url.trim(),
          brand_name: urlForm.brand_name.trim() || undefined,
          category: urlForm.category.trim() || undefined,
        }), (r) => {
          const result = r as { brand_name?: string; crawl_status?: string; products_extracted?: number; errors?: string[] };
          const errors = result.errors?.length ? ` Errors: ${result.errors.join('; ')}` : '';
          return `Researched ${result.brand_name ?? urlForm.url}: ${result.crawl_status ?? 'done'}, ${result.products_extracted ?? 0} products extracted.${errors}`;
        });
        setUrlForm({ url: '', brand_name: '', category: '' });
      }}>
        <div className="form-row">
          <label>Official brand URL *<input value={urlForm.url} onChange={(e) => setUrlForm({ ...urlForm, url: e.target.value })} placeholder="https://brand.example" required /></label>
          <label>Brand name (optional)<input value={urlForm.brand_name} onChange={(e) => setUrlForm({ ...urlForm, brand_name: e.target.value })} placeholder="Leave blank to infer from domain" /></label>
          <label>Category (optional)<input value={urlForm.category} onChange={(e) => setUrlForm({ ...urlForm, category: e.target.value })} placeholder="Streetwear" /></label>
        </div>
        <div className="form-submit">
          <span>Adds a research candidate only — it is not published.</span>
          <button className="solid-button" type="submit" disabled={!!busy || !urlForm.url.trim()}>Research URL <ArrowUpRight size={14} /></button>
        </div>
      </form>

      <div className="admin-layout">
        <section className="admin-queue">
          <div className="section-heading"><span className="index-tag">CANDIDATES</span><span>{candidates.length} in view</span></div>
          <div className="admin-candidate-list">
            {candidates.map((candidate) => (
              <button key={candidate.id} className={`admin-candidate${selectedId === candidate.id ? ' selected' : ''}`} onClick={() => void openCandidate(candidate.id)}>
                <span>
                  <b>{candidate.name}</b>
                  <small>{candidate.category ?? 'Uncategorised'} · {candidate.location ?? 'Location unknown'}</small>
                </span>
                <span className="admin-candidate-meta">
                  <Badge tone={statusTone(candidate.editorial_status)}>{candidate.editorial_status.replace(/_/g, ' ')}</Badge>
                  <small>{scoreLabel(candidate.latest_overall_score)}</small>
                </span>
              </button>
            ))}
            {candidates.length === 0 && <p className="admin-empty">No candidates for this status. Run discovery or research a URL.</p>}
          </div>
        </section>

        <section className="admin-dossier">
          {!dossier && <p className="admin-empty">Select a candidate to inspect its evidence, images, products and evaluation.</p>}
          {dossier && (
            <>
              <div className="admin-dossier-head">
                <div>
                  <span className="index-tag accent">{dossier.brand.editorial_status.replace(/_/g, ' ')}</span>
                  <h2>{dossier.brand.name}</h2>
                  <p>{dossier.brand.description ?? 'No description extracted.'}</p>
                </div>
                <div className="admin-dossier-links">
                  {safeExternalUrl(dossier.brand.official_website) && (
                    <a href={safeExternalUrl(dossier.brand.official_website)!} target="_blank" rel="noopener noreferrer">Official site <ArrowUpRight size={13} /></a>
                  )}
                  {dossier.brand.editorial_status === 'APPROVED' && dossier.brand.slug && (
                    <button className="text-link" onClick={() => onNavigate(`/brands/${encodeURIComponent(dossier.brand.slug)}`)}>View public page</button>
                  )}
                </div>
              </div>

              <div className="admin-facts">
                <div><span>LOCATION</span><b>{dossier.brand.location ?? '—'}</b></div>
                <div><span>CATEGORY</span><b>{dossier.brand.category ?? '—'}</b></div>
                <div><span>SCORE</span><b>{scoreLabel(dossier.latest_evaluation?.overall_score ?? dossier.brand.latest_overall_score)}</b></div>
                <div><span>COMPLETENESS</span><b>{Math.round((dossier.validation.completeness_score ?? 0) * 100)}%</b></div>
                <div><span>EVIDENCE</span><b>{dossier.evidence.length}</b></div>
                <div><span>IMAGES</span><b>{dossier.images.length} ({dossier.images.filter((i) => i.reuse_permission === 'permitted').length} permitted)</b></div>
              </div>

              {dossier.validation.errors.length > 0 && <p className="form-error">Validation errors: {dossier.validation.errors.join('; ')}</p>}
              {dossier.validation.warnings.length > 0 && <p className="admin-note">Warnings: {dossier.validation.warnings.join('; ')}</p>}

              <form className="submission-form admin-edit-form" onSubmit={(event: FormEvent) => {
                event.preventDefault();
                // Send cleared fields as empty strings so an editor can intentionally clear a value.
                const patch: Record<string, string> = {};
                for (const [key, value] of Object.entries(edit)) {
                  patch[key] = value.trim();
                }
                void runAction('save', () => patchIntelligenceCandidate(dossier.brand.id, patch), () => 'Candidate fields saved with a human-verified evidence record.');
              }}>
                <div className="form-row">
                  <label>Name<input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></label>
                  <label>Official website<input value={edit.official_website} onChange={(e) => setEdit({ ...edit, official_website: e.target.value })} /></label>
                  <label>Category<input value={edit.category} onChange={(e) => setEdit({ ...edit, category: e.target.value })} /></label>
                </div>
                <div className="form-row">
                  <label>Subcategory<input value={edit.subcategory} onChange={(e) => setEdit({ ...edit, subcategory: e.target.value })} /></label>
                  <label>Location<input value={edit.location} onChange={(e) => setEdit({ ...edit, location: e.target.value })} /></label>
                </div>
                <label>Description<textarea rows={3} value={edit.description} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></label>
                <label>Brand story<textarea rows={3} value={edit.brand_story} onChange={(e) => setEdit({ ...edit, brand_story: e.target.value })} /></label>
                <div className="form-submit">
                  <span>Edits are recorded as human-verified evidence.</span>
                  <button className="solid-button" type="submit" disabled={!!busy}>{busy === 'save' ? 'Saving…' : 'Save fields'}</button>
                </div>
              </form>

              <div className="admin-review-actions">
                <button className="solid-button" disabled={!!busy} onClick={() => runAction('approve', () => reviewIntelligenceCandidate(dossier.brand.id, 'approve'), () => 'Approved in the research store. Publish to expose it publicly.')}>
                  <Check size={14} /> Approve
                </button>
                <button className="text-link" disabled={!!busy} onClick={() => {
                  if (!window.confirm(`Publish “${dossier.brand.name}” to the public catalogue? Only verified fields and clean product names will be published.`)) return;
                  void runAction('publish', () => publishIntelligenceCandidate(dossier.brand.id), (r) => {
                    const result = r as { products_published?: number; evidence_added?: number; products_skipped?: unknown[]; brand_slug?: string };
                    return `Published /brands/${result.brand_slug}: ${result.products_published ?? 0} products, ${result.evidence_added ?? 0} evidence rows. ${result.products_skipped?.length ?? 0} engine rows skipped (not product pages / duplicates / unusable names).`;
                  });
                }}>{busy === 'publish' ? 'Publishing…' : 'Publish to catalogue'} <ArrowUpRight size={14} /></button>
                <button className="text-link" disabled={!!busy} onClick={() => runAction('needs_review', () => reviewIntelligenceCandidate(dossier.brand.id, 'needs_review', 'Needs editor pass'), () => 'Marked needs review.')}>Needs review</button>
                <button className="text-link" disabled={!!busy} onClick={() => {
                  if (!window.confirm(`Reject “${dossier.brand.name}”? It will not be published.`)) return;
                  void runAction('reject', () => reviewIntelligenceCandidate(dossier.brand.id, 'reject'), () => 'Rejected. It will not be published.');
                }}><X size={14} /> Reject</button>
                <button className="text-link" disabled={!!busy} onClick={() => runAction('research-one', () => researchIntelligenceBrand(dossier.brand.id), () => 'Re-researched from the official site.')}>Re-run research</button>
                <button className="text-link" disabled={!!busy} onClick={() => runAction('evaluate-one', () => evaluateIntelligenceBrand(dossier.brand.id, false), () => 'Re-evaluated deterministically.')}>Re-evaluate</button>
              </div>

              <div className="admin-subsection">
                <div className="section-heading"><span className="index-tag">PRODUCTS / {dossier.publish_preview.length}</span><span>{dossier.publish_preview.filter((p) => !p.reason).length} publishable, {dossier.publish_preview.filter((p) => p.reason).length} skipped</span></div>
                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead><tr><th>Catalogue name</th><th>Extracted name</th><th>Price</th><th>Source</th></tr></thead>
                    <tbody>
                      {dossier.publish_preview.slice(0, 60).map((plan) => (
                        <tr key={plan.engine_product_id} className={plan.reason ? 'admin-run-error' : undefined}>
                          <td>{plan.publish_name ?? <Badge tone="bad">{plan.reason?.replace(/_/g, ' ') ?? 'skip'}</Badge>}</td>
                          <td>
                            <small>{plan.raw_name || '—'}</small>{' '}
                            {looksLikeJunkTitle(plan.raw_name) && <Badge tone="warn">scraped junk title</Badge>}
                          </td>
                          <td>{priceLabel(plan.price, plan.currency)}</td>
                          <td>{safeExternalUrl(plan.product_url) ? <a href={safeExternalUrl(plan.product_url)!} target="_blank" rel="noopener noreferrer">product page <ArrowUpRight size={11} /></a> : <small>invalid link</small>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {dossier.publish_preview.length > 60 && <p className="admin-note">Showing the first 60 of {dossier.publish_preview.length} extracted products.</p>}
                  <p className="admin-note">“Catalogue name” is what publishing will create. Records whose URL is a collection page, a duplicate, or has no recoverable name are skipped and listed with their reason.</p>
                </div>
              </div>

              <div className="admin-subsection">
                <div className="section-heading"><span className="index-tag">IMAGES / {dossier.images.length}</span><span>Photo review lives in Photo Check</span></div>
                <p className="admin-note">
                  Image approval and Keep decisions are managed in Photo Check against the PostgreSQL image asset store.
                  {' '}
                  <button className="text-link" type="button" onClick={() => onNavigate('/admin/photo-check')}>Open Photo Check <ArrowUpRight size={12} /></button>
                </p>
                <div className="admin-image-grid">
                  {dossier.images.slice(0, 12).map((image) => (
                    <div className="admin-image" key={image.id}>
                      {image.reuse_permission === 'permitted' ? <img src={image.image_url} alt={image.alt_text ?? ''} loading="lazy" /> : <div className="admin-image-blocked">not cleared</div>}
                      <div>
                        <Badge tone={image.reuse_permission === 'permitted' ? 'ok' : image.reuse_permission === 'restricted' ? 'bad' : 'warn'}>{image.reuse_permission}</Badge>
                        {image.is_cleared_asset && <Badge tone="ok">cleared asset</Badge>}
                        <br />
                        <small>{image.alt_text ?? image.image_url.split('/').pop()}</small>
                      </div>
                    </div>
                  ))}
                  {dossier.images.length === 0 && <p className="admin-empty">No images discovered.</p>}
                </div>
              </div>

              <div className="admin-subsection">
                <div className="section-heading"><span className="index-tag">EVIDENCE / {dossier.evidence.length}</span><span>Field-level provenance</span></div>
                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead><tr><th>Field</th><th>Value</th><th>Method</th><th>Source</th></tr></thead>
                    <tbody>
                      {dossier.evidence.slice(0, 80).map((row) => (
                        <tr key={row.id}>
                          <td>{row.field_name}</td>
                          <td>{row.extracted_value.slice(0, 160)}</td>
                          <td>{row.extraction_method}</td>
                          <td>{safeExternalUrl(row.source_url) ? <a href={safeExternalUrl(row.source_url)!} target="_blank" rel="noopener noreferrer">source <ArrowUpRight size={11} /></a> : <small>invalid link</small>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {dossier.evidence.length > 80 && <p className="admin-note">Showing the first 80 of {dossier.evidence.length} evidence rows.</p>}
                </div>
              </div>

              {dossier.latest_evaluation && (
                <div className="admin-subsection">
                  <div className="section-heading"><span className="index-tag">EVALUATION / {dossier.latest_evaluation.evaluation_method}</span><span>{scoreLabel(dossier.latest_evaluation.overall_score)} / 100</span></div>
                  <p>{dossier.latest_evaluation.explanation}</p>
                  <p className="admin-note">{dossier.latest_evaluation.is_subjective_assessment ? 'Subjective editorial assessment.' : 'Deterministic assessment.'} Recommendation: {dossier.latest_evaluation.recommendation}. Confidence: {dossier.latest_evaluation.confidence_level}.</p>
                </div>
              )}

              {dossier.reviews.length > 0 && (
                <div className="admin-subsection">
                  <div className="section-heading"><span className="index-tag">REVIEW LOG / {dossier.reviews.length}</span><span>Human decisions</span></div>
                  <div className="admin-table-wrap">
                    <table className="admin-table">
                      <thead><tr><th>Action</th><th>Reviewer</th><th>Notes</th><th>When</th></tr></thead>
                      <tbody>
                        {dossier.reviews.map((review) => (
                          <tr key={review.id}>
                            <td>{review.action}</td>
                            <td>{review.reviewer}</td>
                            <td>{review.notes ?? '—'}</td>
                            <td>{new Date(review.reviewed_at).toLocaleString('en-IN')}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </div>

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">SOURCES / {sources.length}</span><span>Discovery inputs</span></div>
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead><tr><th>Name</th><th>Type</th><th>Status</th><th>Permission notes</th><th>Enabled</th></tr></thead>
            <tbody>
              {sources.map((source) => (
                <tr key={source.id}>
                  <td>{safeExternalUrl(source.url) ? <a href={safeExternalUrl(source.url)!} target="_blank" rel="noopener noreferrer">{source.name} <ArrowUpRight size={11} /></a> : <span>{source.name}</span>}</td>
                  <td>{source.source_type}</td>
                  <td>{source.crawl_status}</td>
                  <td>{source.permission_notes}</td>
                  <td>
                    <button className="text-link" disabled={!!busy} onClick={() => runAction('source', () => setIntelligenceSourceEnabled(source.id, !source.enabled), (result) => {
                      const updated = result as IntelligenceSource;
                      return `${updated.name ?? source.name} ${updated.enabled ? 'enabled' : 'disabled'}.`;
                    })}>
                      {source.enabled ? 'Disable' : 'Enable'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">RUNS / FAILURES</span><span>Most recent engine operations</span></div>
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead><tr><th>Action</th><th>Stage</th><th>Started</th><th>Finished</th><th>Result / error</th></tr></thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id} className={run.error ? 'admin-run-error' : undefined}>
                  <td>{run.action ?? '—'}{run.input_url ? <small> {run.input_url}</small> : null}</td>
                  <td>{run.stage}</td>
                  <td>{run.created_at ? new Date(run.created_at).toLocaleString('en-IN') : '—'}</td>
                  <td>{run.completed_at ? new Date(run.completed_at).toLocaleString('en-IN') : 'running'}</td>
                  <td>{run.error ?? <code>{runSummary(run.result)}</code>}</td>
                </tr>
              ))}
              {runs.length === 0 && <tr><td colSpan={5}>No runs recorded yet.</td></tr>}
            </tbody>
          </table>
        </div>
        {pendingLabel && <p className="admin-note">{pendingLabel}</p>}
      </section>

      {opsNotice && (
        <p className={opsNotice.kind === 'ok' ? 'admin-notice' : 'form-error'} role={opsNotice.kind === 'error' ? 'alert' : 'status'}>
          {opsNotice.text}
        </p>
      )}

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">SUBMISSIONS / {submissions.filter((s) => s.status === 'received' || s.status === 'under_review').length} OPEN</span><span>Reader submissions</span></div>
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead><tr><th>Kind</th><th>Title</th><th>Status</th><th>Review</th></tr></thead>
            <tbody>
              {submissions.slice(0, 40).map((sub) => (
                <tr key={sub.id}>
                  <td>{sub.kind}</td>
                  <td>{sub.title || 'Untitled submission'}</td>
                  <td><Badge tone={sub.status === 'accepted' ? 'ok' : sub.status === 'rejected' ? 'bad' : 'warn'}>{sub.status.replace(/_/g, ' ')}</Badge></td>
                  <td>
                    {sub.status === 'received' || sub.status === 'under_review' ? (
                      <div className="detail-actions">
                        <button className="text-link" disabled={!!busy} onClick={() => runOpsAction('submission', () => reviewAdminSubmission(sub.id, 'accepted', 'Accepted by editor'), () => 'Submission accepted.')}>Accept</button>
                        <button className="text-link" disabled={!!busy} onClick={() => {
                          if (!window.confirm('Reject this submission?')) return;
                          void runOpsAction('submission', () => reviewAdminSubmission(sub.id, 'rejected', 'Rejected by editor'), () => 'Submission rejected.');
                        }}>Reject</button>
                      </div>
                    ) : (
                      <small>Reviewed</small>
                    )}
                  </td>
                </tr>
              ))}
              {submissions.length === 0 && <tr><td colSpan={4}>No submissions yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">CATALOGUE LIFECYCLE</span><span>Publish, archive or send back for recheck</span></div>
        <form className="submission-form admin-url-form" onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (!lifecycle.id.trim()) return;
          if ((lifecycle.status === 'archived' || lifecycle.status === 'rejected') && !window.confirm(`Set this ${lifecycle.entity.slice(0, -1)} to ${lifecycle.status}? It will leave the public catalogue.`)) return;
          void runOpsAction('lifecycle', () => setAdminEntityStatus(lifecycle.entity, lifecycle.id.trim(), lifecycle.status, lifecycle.notes.trim() || undefined), (r) => {
            const out = r as { id: string; publication_status: string };
            return `Updated ${out.id} to ${out.publication_status}.`;
          });
        }}>
          <div className="form-row">
            <label>Record type
              <select value={lifecycle.entity} onChange={(e) => setLifecycle({ ...lifecycle, entity: e.target.value as typeof lifecycle.entity })}>
                <option value="brands">Brand</option>
                <option value="products">Product</option>
                <option value="events">Event</option>
              </select>
            </label>
            <label>Record UUID *<input value={lifecycle.id} onChange={(e) => setLifecycle({ ...lifecycle, id: e.target.value })} placeholder="UUID from catalogue or audit" required /></label>
            <label>New status
              <select value={lifecycle.status} onChange={(e) => setLifecycle({ ...lifecycle, status: e.target.value })}>
                <option value="published">published</option>
                <option value="needs_recheck">needs_recheck</option>
                <option value="archived">archived</option>
                <option value="rejected">rejected</option>
                <option value="draft">draft</option>
              </select>
            </label>
          </div>
          <label>Notes<input value={lifecycle.notes} onChange={(e) => setLifecycle({ ...lifecycle, notes: e.target.value })} placeholder="Reason for the change (stored in audit log)" /></label>
          <div className="form-submit">
            <span>Only permitted status transitions are accepted by the backend.</span>
            <button className="solid-button" type="submit" disabled={!!busy}>{busy === 'lifecycle' ? 'Updating…' : 'Update status'}</button>
          </div>
        </form>
      </section>

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">SAFE IMAGE BACKFILL</span><span>Uses existing catalogue images only</span></div>
        <div className="admin-actions">
          <button className="text-link" disabled={!!busy} onClick={() => {
            if (!window.confirm('Backfill image assets from existing catalogue image URLs? This does not fetch new images.')) return;
            void runOpsAction('backfill', () => runImageBackfill(), (r) => {
              const out = r as Record<string, unknown>;
              return `Backfill complete: ${JSON.stringify(out).slice(0, 200)}`;
            });
          }}>{busy === 'backfill' ? 'Backfilling…' : 'Run safe image backfill'}</button>
        </div>
      </section>

      <section className="admin-subsection">
        <div className="section-heading"><span className="index-tag">AUDIT LOG / {auditLogs.length}</span><span>Recent privileged actions</span></div>
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td>{log.created_at ? new Date(log.created_at).toLocaleString('en-IN') : '—'}</td>
                  <td>{log.actor_email ?? 'system'}</td>
                  <td>{log.action}</td>
                  <td>{log.entity_type ?? '—'}{log.entity_id ? ` / ${log.entity_id.slice(0, 8)}…` : ''}</td>
                  <td>{log.detail ?? '—'}</td>
                </tr>
              ))}
              {auditLogs.length === 0 && <tr><td colSpan={5}>No audit entries yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
