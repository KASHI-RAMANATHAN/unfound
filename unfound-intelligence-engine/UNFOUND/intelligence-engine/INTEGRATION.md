# UNFOUND Intelligence Engine — Backend Integration Contract

This document defines the stable Python service contract for integrating **UNFOUND Intelligence Engine** into the FastAPI-based UNFOUND backend at a later stage.

## Architecture Boundary

- All pipeline capabilities are exposed through `intelligence_engine.service.IntelligenceEngineService`.
- All inputs and outputs use **Pydantic v2** schemas defined in `intelligence_engine.schemas`.
- Business logic is decoupled from the CLI (`intelligence_engine.main`), SQLAlchemy ORM (`intelligence_engine.storage.models`), and optional AI provider (`intelligence_engine.integrations.ai_provider`).
- Storage defaults to SQLite (`sqlite:///data/unfound_intelligence.db`) and can be switched to PostgreSQL via `DATABASE_URL` (e.g., `postgresql+psycopg://user:pass@host:5432/unfound`) without changing service method signatures.

## Service Initialization

```python
from intelligence_engine.config import EngineConfig, load_config
from intelligence_engine.service import IntelligenceEngineService

config: EngineConfig = load_config()
engine = IntelligenceEngineService(config=config)
engine.init_db(load_default_sources=True)
```

In FastAPI, instantiate `IntelligenceEngineService` once on application lifespan startup (or inject via `Depends(...)`).

## Public Python Methods & Schemas

### 1. Candidate Discovery
```python
result: DiscoveryBatchResult = engine.discover_candidates(
    source_id: Optional[str] = None,
    limit: Optional[int] = None,
)
```
Also supports direct candidate registration:
```python
brand, created = engine.register_candidate(candidate: BrandCandidate)
```

### 2. Brand Research & Product/Image Extraction
```python
res: ResearchResult = engine.research_brand_by_url(
    brand_url: str,
    brand_name: Optional[str] = None,
    category: Optional[str] = None,
)
res: Optional[ResearchResult] = engine.research_brand(brand_id: str)
batch: list[ResearchResult] = engine.research_pending_batch(batch_size: int = 10)
```

### 3. Retrieving Products & Image References
```python
products: list[ProductRead] = engine.get_brand_products(brand_id: str)
images: list[ImageReferenceRead] = engine.get_brand_images(brand_id: str)
```
**Image Permission Rule for UNFOUND Frontend/Backend**:
Check `image.is_cleared_asset` and `image.reuse_permission` (`"permitted"`, `"restricted"`, `"unknown"`). When `is_cleared_asset` is `False`, do **not** rehost the file; link to `image.image_url` / `image.source_page_url` only if permitted by product/editorial policy, or render a cleared fallback asset.

### 4. Brand Evaluation
```python
evaluation: Optional[EvaluationRead] = engine.evaluate_brand(
    brand_id: str,
    use_ai: bool = True,
)
evaluations: list[EvaluationRead] = engine.evaluate_all_researched(
    use_ai: bool = True,
    limit: int = 50,
)
```
Note: `evaluation.is_subjective_assessment` is always `True`, and `evaluation.evaluation_method` explicitly distinguishes `"deterministic"` from `"groq_ai"`.

### 5. Human Review & Quality Control
```python
dossier: Optional[BrandReviewDossier] = engine.get_brand_dossier(brand_id: str)
updated: Optional[BrandRead] = engine.edit_brand(brand_id: str, patch: BrandUpdate, reviewer: str, notes: Optional[str] = None)
updated: Optional[BrandRead] = engine.review_brand(brand_id: str, action: ReviewAction, reviewer: str, notes: Optional[str] = None)
```

### 6. Retrieving Approved Records & Exporting Data
```python
approved: list[BrandBundleExport] = engine.get_approved_brands(limit: int = 200)
bundles: list[BrandBundleExport] = engine.build_export_bundles(status: Optional[BrandStatus] = BrandStatus.APPROVED, limit: int = 500)
output_path, count = engine.export_records(output_path: Optional[Path] = None, fmt: str = "json", status: Optional[BrandStatus] = BrandStatus.APPROVED)
```

### 7. Pipeline Diagnostics
```python
stats: PipelineStats = engine.get_stats()
```

## Recommended FastAPI Integration Pattern

- Schedule `discover_candidates`, `research_pending_batch`, and `evaluate_all_researched` via background workers (or Celery/ARQ/FastAPI `BackgroundTasks`) rather than blocking user-facing HTTP requests.
- Sync `engine.get_approved_brands()` into UNFOUND's primary catalog tables only when `brand.editorial_status == BrandStatus.APPROVED`.
- Never expose `GROQ_API_KEY` or internal crawler configuration over public FastAPI routes.
