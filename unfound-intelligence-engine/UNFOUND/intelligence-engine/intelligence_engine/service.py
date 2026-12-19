"""Clean Python service interface (Future Integration Contract for UNFOUND FastAPI backend)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import httpx

from intelligence_engine.config import EngineConfig, load_config
from intelligence_engine.crawler.extraction import BrandResearcher
from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.discovery.candidate_discovery import CandidateDiscoverer
from intelligence_engine.discovery.deduplication import canonical_domain, normalize_website_url
from intelligence_engine.discovery.source_registry import SourceRegistry
from intelligence_engine.evaluation.ai_evaluator import BrandEvaluator
from intelligence_engine.export.json_export import export_bundles_json, export_bundles_jsonl
from intelligence_engine.integrations.ai_provider import AIProvider, GroqAIProvider
from intelligence_engine.review.review_manager import BrandReviewDossier, ReviewManager
from intelligence_engine.schemas import (
    BrandBundleExport,
    BrandCandidate,
    BrandRead,
    BrandStatus,
    BrandUpdate,
    DiscoveryBatchResult,
    EvaluationRead,
    ImageReferenceRead,
    PipelineStats,
    ProductRead,
    ResearchResult,
    ReviewAction,
    SourceCreate,
    SourceRead,
)
from intelligence_engine.storage.database import DatabaseManager, create_database_manager
from intelligence_engine.storage.repositories import (
    BrandRepository,
    CacheRepository,
    EvaluationRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
    ReviewRepository,
    SourceRepository,
    collect_pipeline_stats,
)


class IntelligenceEngineService:
    """High-level facade exposing stable Pydantic-typed operations for CLI and future FastAPI callers."""

    def __init__(
        self,
        config: Optional[EngineConfig] = None,
        db: Optional[DatabaseManager] = None,
        transport: Optional[httpx.BaseTransport] = None,
        ai_provider: Optional[AIProvider] = None,
    ) -> None:
        self.config = config or load_config()
        self.db = db or create_database_manager(self.config.resolved_database_url())
        self._transport = transport
        self._custom_ai_provider = ai_provider

    def init_db(self, load_default_sources: bool = True) -> int:
        self.db.create_tables()
        if not load_default_sources:
            return 0
        sources_path = self.config.resolved_sources_file()
        if not sources_path.exists():
            return 0
        with self.db.session() as session:
            registry = SourceRegistry(SourceRepository(session))
            loaded = registry.load_from_file(sources_path)
            return len(loaded)

    def add_source(self, source: SourceCreate) -> SourceRead:
        with self.db.session() as session:
            return SourceRegistry(SourceRepository(session)).add_source(source)

    def list_sources(self, enabled_only: bool = False) -> list[SourceRead]:
        with self.db.session() as session:
            return SourceRegistry(SourceRepository(session)).list_sources(enabled_only=enabled_only)

    def set_source_enabled(self, source_id: str, enabled: bool) -> Optional[SourceRead]:
        with self.db.session() as session:
            return SourceRegistry(SourceRepository(session)).set_enabled(source_id, enabled)

    def discover_candidates(
        self,
        source_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> DiscoveryBatchResult:
        with self.db.session() as session:
            cache_repo = CacheRepository(session)
            fetcher = PoliteFetcher(
                config=self.config,
                cache_repo=cache_repo,
                transport=self._transport,
            )
            discoverer = CandidateDiscoverer(
                registry=SourceRegistry(SourceRepository(session)),
                brand_repo=BrandRepository(session),
                fetcher=fetcher,
            )
            return discoverer.discover(source_id=source_id, limit=limit)

    def register_candidate(self, candidate: BrandCandidate) -> tuple[BrandRead, bool]:
        with self.db.session() as session:
            repo = BrandRepository(session)
            normalized = candidate.model_copy(
                update={"official_website": normalize_website_url(candidate.official_website, root_only=True)}
            )
            return repo.create_from_candidate(normalized)

    def research_brand_by_url(
        self,
        brand_url: str,
        brand_name: Optional[str] = None,
        category: Optional[str] = None,
    ) -> ResearchResult:
        normalized_url = normalize_website_url(brand_url, root_only=True)
        domain = canonical_domain(normalized_url)
        inferred_name = brand_name or domain.split(".")[0].replace("-", " ").title()

        with self.db.session() as session:
            brand_repo = BrandRepository(session)
            existing = brand_repo.get_by_domain(domain)
            if existing is None:
                created, _ = brand_repo.create_from_candidate(
                    BrandCandidate(
                        name=inferred_name,
                        official_website=normalized_url,
                        category=category,
                        discovery_source="direct_url",
                        discovery_source_url=normalized_url,
                    )
                )
                brand_row = brand_repo.get_by_id(created.id)
            else:
                brand_row = existing

            assert brand_row is not None
            fetcher = PoliteFetcher(
                config=self.config,
                cache_repo=CacheRepository(session),
                transport=self._transport,
            )
            researcher = BrandResearcher(
                config=self.config,
                fetcher=fetcher,
                brand_repo=brand_repo,
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
            )
            return researcher.research_brand(brand_row)

    def research_brand(self, brand_id: str) -> Optional[ResearchResult]:
        with self.db.session() as session:
            brand_repo = BrandRepository(session)
            brand_row = brand_repo.get_by_id(brand_id)
            if brand_row is None:
                return None
            fetcher = PoliteFetcher(
                config=self.config,
                cache_repo=CacheRepository(session),
                transport=self._transport,
            )
            researcher = BrandResearcher(
                config=self.config,
                fetcher=fetcher,
                brand_repo=brand_repo,
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
            )
            return researcher.research_brand(brand_row)

    def research_pending_batch(self, batch_size: int = 10) -> list[ResearchResult]:
        with self.db.session() as session:
            brand_repo = BrandRepository(session)
            pending = brand_repo.list_for_research(limit=batch_size)
            fetcher = PoliteFetcher(
                config=self.config,
                cache_repo=CacheRepository(session),
                transport=self._transport,
            )
            researcher = BrandResearcher(
                config=self.config,
                fetcher=fetcher,
                brand_repo=brand_repo,
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
            )
            return [researcher.research_brand(row) for row in pending]

    def evaluate_brand(self, brand_id: str, use_ai: bool = True) -> Optional[EvaluationRead]:
        with self.db.session() as session:
            brand_repo = BrandRepository(session)
            brand_row = brand_repo.get_by_id(brand_id)
            if not brand_row:
                return None
            brand = BrandRead.model_validate(brand_row)
            products = ProductRepository(session).list_by_brand(brand_id)
            images = ImageRepository(session).list_by_brand(brand_id)

            ai_provider = self._custom_ai_provider or GroqAIProvider(
                config=self.config,
                cache_repo=CacheRepository(session),
                transport=self._transport,
            )
            evaluator = BrandEvaluator(ai_provider=ai_provider)
            result = evaluator.evaluate(brand, products, images, use_ai=use_ai)
            return EvaluationRepository(session).save_evaluation(result)

    def evaluate_all_researched(self, use_ai: bool = True, limit: int = 50) -> list[EvaluationRead]:
        with self.db.session() as session:
            brands = BrandRepository(session).list_brands(status=BrandStatus.RESEARCHED, limit=limit)
            brand_ids = [b.id for b in brands]

        results: list[EvaluationRead] = []
        for bid in brand_ids:
            ev = self.evaluate_brand(bid, use_ai=use_ai)
            if ev:
                results.append(ev)
        return results

    def list_brands(self, status: Optional[BrandStatus] = None, limit: int = 100) -> list[BrandRead]:
        with self.db.session() as session:
            return BrandRepository(session).list_brands(status=status, limit=limit)

    def get_brand_products(self, brand_id: str) -> list[ProductRead]:
        with self.db.session() as session:
            return ProductRepository(session).list_by_brand(brand_id)

    def get_brand_images(self, brand_id: str) -> list[ImageReferenceRead]:
        with self.db.session() as session:
            return ImageRepository(session).list_by_brand(brand_id)

    def get_brand_dossier(self, brand_id: str) -> Optional[BrandReviewDossier]:
        with self.db.session() as session:
            manager = ReviewManager(
                brand_repo=BrandRepository(session),
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
                evaluation_repo=EvaluationRepository(session),
                review_repo=ReviewRepository(session),
            )
            return manager.get_dossier(brand_id)

    def edit_brand(
        self,
        brand_id: str,
        patch: BrandUpdate,
        reviewer: str = "human_editor",
        notes: Optional[str] = None,
    ) -> Optional[BrandRead]:
        with self.db.session() as session:
            manager = ReviewManager(
                brand_repo=BrandRepository(session),
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
                evaluation_repo=EvaluationRepository(session),
                review_repo=ReviewRepository(session),
            )
            return manager.edit_brand_fields(brand_id, patch, reviewer=reviewer, notes=notes)

    def review_brand(
        self,
        brand_id: str,
        action: ReviewAction,
        reviewer: str = "human_editor",
        notes: Optional[str] = None,
    ) -> Optional[BrandRead]:
        with self.db.session() as session:
            manager = ReviewManager(
                brand_repo=BrandRepository(session),
                product_repo=ProductRepository(session),
                image_repo=ImageRepository(session),
                evidence_repo=EvidenceRepository(session),
                evaluation_repo=EvaluationRepository(session),
                review_repo=ReviewRepository(session),
            )
            return manager.decide(brand_id, action, reviewer=reviewer, notes=notes)

    def get_approved_brands(self, limit: int = 200) -> list[BrandBundleExport]:
        return self.build_export_bundles(status=BrandStatus.APPROVED, limit=limit)

    def build_export_bundles(
        self,
        status: Optional[BrandStatus] = BrandStatus.APPROVED,
        limit: int = 500,
    ) -> list[BrandBundleExport]:
        with self.db.session() as session:
            brands = BrandRepository(session).list_brands(status=status, limit=limit)
            product_repo = ProductRepository(session)
            image_repo = ImageRepository(session)
            evidence_repo = EvidenceRepository(session)
            eval_repo = EvaluationRepository(session)
            review_repo = ReviewRepository(session)

            bundles: list[BrandBundleExport] = []
            for b in brands:
                products = product_repo.list_by_brand(b.id)
                evidence = evidence_repo.list_for_entity("brand", b.id)
                for p in products:
                    evidence.extend(evidence_repo.list_for_entity("product", p.id))
                bundles.append(
                    BrandBundleExport(
                        brand=b,
                        products=products,
                        image_references=image_repo.list_by_brand(b.id),
                        evidence=evidence,
                        latest_evaluation=eval_repo.get_latest_for_brand(b.id),
                        reviews=review_repo.list_by_brand(b.id),
                    )
                )
            return bundles

    def export_records(
        self,
        output_path: Optional[Path] = None,
        fmt: str = "json",
        status: Optional[BrandStatus] = BrandStatus.APPROVED,
    ) -> tuple[Path, int]:
        bundles = self.build_export_bundles(status=status)
        export_dir = self.config.resolved_export_dir()
        ext = "jsonl" if fmt.lower() == "jsonl" else "json"
        target = output_path or (export_dir / f"unfound_brands_{status.value.lower() if status else 'all'}.{ext}")
        if ext == "jsonl":
            export_bundles_jsonl(bundles, target)
        else:
            export_bundles_json(bundles, target)
        return target, len(bundles)

    def get_stats(self) -> PipelineStats:
        with self.db.session() as session:
            return collect_pipeline_stats(session)
