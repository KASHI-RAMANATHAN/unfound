"""CLI entry point for UNFOUND Intelligence Engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from intelligence_engine.config import configure_logging, load_config
from intelligence_engine.schemas import (
    BrandStatus,
    BrandUpdate,
    DiscoveryMethod,
    ReviewAction,
    SourceCreate,
    SourceType,
)
from intelligence_engine.service import IntelligenceEngineService


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, default=str, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m intelligence_engine.main",
        description="UNFOUND Intelligence Engine — Indian Independent Brand Discovery, Research & Evaluation CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init-db
    p_init = sub.add_parser("init-db", help="Initialize database schema and load default sources")
    p_init.add_argument("--no-sources", action="store_true", help="Skip loading default data/sources.json")

    # sources
    p_src = sub.add_parser("sources", help="Manage discovery sources")
    src_sub = p_src.add_subparsers(dest="sources_cmd", required=True)
    src_sub.add_parser("list", help="List configured discovery sources")

    p_src_add = src_sub.add_parser("add", help="Add a discovery source")
    p_src_add.add_argument("--name", required=True)
    p_src_add.add_argument("--url", required=True)
    p_src_add.add_argument("--type", dest="source_type", default="directory", choices=[t.value for t in SourceType])
    p_src_add.add_argument("--method", default="html_links", choices=[m.value for m in DiscoveryMethod])
    p_src_add.add_argument("--notes", default="Publicly accessible source")

    p_src_en = src_sub.add_parser("enable", help="Enable a source by ID")
    p_src_en.add_argument("source_id")
    p_src_dis = src_sub.add_parser("disable", help="Disable a problematic source by ID")
    p_src_dis.add_argument("source_id")

    # discover
    p_disc = sub.add_parser("discover", help="Run brand candidate discovery from enabled sources")
    p_disc.add_argument("--source-id", default=None)
    p_disc.add_argument("--limit", type=int, default=None)

    # research
    p_res = sub.add_parser("research", help="Research a brand URL, brand ID, or pending batch")
    p_res.add_argument("--brand-url", default=None, help="Official website URL to research directly")
    p_res.add_argument("--brand-name", default=None, help="Optional brand name for --brand-url")
    p_res.add_argument("--brand-id", default=None, help="Existing brand ID to research")
    p_res.add_argument("--batch-size", type=int, default=10, help="Pending batch size when no URL/ID given")

    # evaluate
    p_eval = sub.add_parser("evaluate", help="Evaluate researched brands (AI optional, deterministic fallback)")
    p_eval.add_argument("--brand-id", default=None)
    p_eval.add_argument("--limit", type=int, default=50)
    p_eval.add_argument("--no-ai", action="store_true", help="Force deterministic evaluation even if GROQ_API_KEY is set")

    # review
    p_rev = sub.add_parser("review", help="Human review and editorial approval workflow")
    rev_sub = p_rev.add_subparsers(dest="review_cmd", required=True)

    p_rev_list = rev_sub.add_parser("list", help="List brands in pipeline/review queue")
    p_rev_list.add_argument("--status", default=None, choices=[s.value for s in BrandStatus])
    p_rev_list.add_argument("--limit", type=int, default=50)

    p_rev_show = rev_sub.add_parser("show", help="Inspect full brand dossier (products, evidence, images, evaluation)")
    p_rev_show.add_argument("brand_id")

    p_rev_edit = rev_sub.add_parser("edit", help="Edit extracted brand fields and record human verification")
    p_rev_edit.add_argument("brand_id")
    p_rev_edit.add_argument("--name", default=None)
    p_rev_edit.add_argument("--category", default=None)
    p_rev_edit.add_argument("--location", default=None)
    p_rev_edit.add_argument("--description", default=None)
    p_rev_edit.add_argument("--brand-story", default=None)
    p_rev_edit.add_argument("--reviewer", default="human_editor")
    p_rev_edit.add_argument("--notes", default=None)

    for action_name in ("approve", "reject", "needs-review", "requeue"):
        p_act = rev_sub.add_parser(action_name, help=f"Mark brand as {action_name}")
        p_act.add_argument("brand_id")
        p_act.add_argument("--reviewer", default="human_editor")
        p_act.add_argument("--notes", default=None)

    # export
    p_exp = sub.add_parser("export", help="Export structured brand records to JSON or JSONL")
    p_exp.add_argument("--status", default="APPROVED", choices=[s.value for s in BrandStatus] + ["ALL"])
    p_exp.add_argument("--format", dest="fmt", default="json", choices=["json", "jsonl"])
    p_exp.add_argument("--output", default=None)

    # run-batch
    p_batch = sub.add_parser("run-batch", help="Run discover -> research -> evaluate batch pipeline")
    p_batch.add_argument("--discover-limit", type=int, default=15)
    p_batch.add_argument("--research-limit", type=int, default=15)
    p_batch.add_argument("--no-ai", action="store_true")

    # stats
    sub.add_parser("stats", help="Show pipeline statistics")

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    config = load_config()
    configure_logging(config.log_level)
    service = IntelligenceEngineService(config=config)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init-db":
        loaded = service.init_db(load_default_sources=not args.no_sources)
        _print_json({"status": "initialized", "sources_loaded": loaded, "database": config.database_url})
        return 0

    # Ensure tables exist before commands
    service.db.create_tables()

    if args.command == "sources":
        if args.sources_cmd == "list":
            _print_json([s.model_dump(mode="json") for s in service.list_sources()])
            return 0
        if args.sources_cmd == "add":
            created = service.add_source(
                SourceCreate(
                    name=args.name,
                    url=args.url,
                    source_type=SourceType(args.source_type),
                    discovery_method=DiscoveryMethod(args.method),
                    permission_notes=args.notes,
                )
            )
            _print_json(created.model_dump(mode="json"))
            return 0
        if args.sources_cmd == "enable":
            updated = service.set_source_enabled(args.source_id, True)
            if not updated:
                print(f"Source not found: {args.source_id}", file=sys.stderr)
                return 1
            _print_json(updated.model_dump(mode="json"))
            return 0
        if args.sources_cmd == "disable":
            updated = service.set_source_enabled(args.source_id, False)
            if not updated:
                print(f"Source not found: {args.source_id}", file=sys.stderr)
                return 1
            _print_json(updated.model_dump(mode="json"))
            return 0

    if args.command == "discover":
        res = service.discover_candidates(source_id=args.source_id, limit=args.limit)
        _print_json(res.model_dump(mode="json"))
        return 0

    if args.command == "research":
        if args.brand_url:
            res = service.research_brand_by_url(args.brand_url, brand_name=args.brand_name)
            _print_json(res.model_dump(mode="json"))
            return 0
        if args.brand_id:
            res = service.research_brand(args.brand_id)
            if not res:
                print(f"Brand not found: {args.brand_id}", file=sys.stderr)
                return 1
            _print_json(res.model_dump(mode="json"))
            return 0
        results = service.research_pending_batch(batch_size=args.batch_size)
        _print_json([r.model_dump(mode="json") for r in results])
        return 0

    if args.command == "evaluate":
        use_ai = not args.no_ai
        if args.brand_id:
            ev = service.evaluate_brand(args.brand_id, use_ai=use_ai)
            if not ev:
                print(f"Brand not found: {args.brand_id}", file=sys.stderr)
                return 1
            _print_json(ev.model_dump(mode="json"))
            return 0
        evs = service.evaluate_all_researched(use_ai=use_ai, limit=args.limit)
        _print_json([e.model_dump(mode="json") for e in evs])
        return 0

    if args.command == "review":
        if args.review_cmd == "list":
            status = BrandStatus(args.status) if args.status else None
            brands = service.list_brands(status=status, limit=args.limit)
            _print_json([b.model_dump(mode="json") for b in brands])
            return 0
        if args.review_cmd == "show":
            dossier = service.get_brand_dossier(args.brand_id)
            if not dossier:
                print(f"Brand not found: {args.brand_id}", file=sys.stderr)
                return 1
            _print_json(
                {
                    "brand": dossier.brand.model_dump(mode="json"),
                    "products": [p.model_dump(mode="json") for p in dossier.products],
                    "images": [i.model_dump(mode="json") for i in dossier.images],
                    "evidence": [e.model_dump(mode="json") for e in dossier.evidence],
                    "latest_evaluation": dossier.latest_evaluation.model_dump(mode="json")
                    if dossier.latest_evaluation
                    else None,
                    "reviews": [r.model_dump(mode="json") for r in dossier.reviews],
                    "validation": dossier.validation.__dict__,
                }
            )
            return 0
        if args.review_cmd == "edit":
            patch = BrandUpdate(
                name=args.name,
                category=args.category,
                location=args.location,
                description=args.description,
                brand_story=args.brand_story,
            )
            updated = service.edit_brand(args.brand_id, patch, reviewer=args.reviewer, notes=args.notes)
            if not updated:
                print(f"Brand not found: {args.brand_id}", file=sys.stderr)
                return 1
            _print_json(updated.model_dump(mode="json"))
            return 0

        action_map = {
            "approve": ReviewAction.APPROVE,
            "reject": ReviewAction.REJECT,
            "needs-review": ReviewAction.NEEDS_REVIEW,
            "requeue": ReviewAction.REQUEUE_RESEARCH,
        }
        updated = service.review_brand(
            args.brand_id,
            action=action_map[args.review_cmd],
            reviewer=args.reviewer,
            notes=args.notes,
        )
        if not updated:
            print(f"Brand not found: {args.brand_id}", file=sys.stderr)
            return 1
        _print_json(updated.model_dump(mode="json"))
        return 0

    if args.command == "export":
        status = None if args.status == "ALL" else BrandStatus(args.status)
        out = Path(args.output) if args.output else None
        path, count = service.export_records(output_path=out, fmt=args.fmt, status=status)
        _print_json({"exported_count": count, "format": args.fmt, "output_path": str(path)})
        return 0

    if args.command == "run-batch":
        disc = service.discover_candidates(limit=args.discover_limit)
        res = service.research_pending_batch(batch_size=args.research_limit)
        evs = service.evaluate_all_researched(use_ai=not args.no_ai, limit=args.research_limit)
        _print_json(
            {
                "discovery": disc.model_dump(mode="json"),
                "researched_count": len(res),
                "research_summary": [r.model_dump(mode="json") for r in res],
                "evaluated_count": len(evs),
            }
        )
        return 0

    if args.command == "stats":
        _print_json(service.get_stats().model_dump(mode="json"))
        return 0

    return 1


def cli() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    cli()
