"""OpenAPI 3.0 specification for UNFOUND Sale Radar REST API."""

from __future__ import annotations

from typing import Any


def build_openapi_spec() -> dict[str, Any]:
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "UNFOUND Sale Radar API",
            "version": "1.0.0",
            "description": (
                "Standalone discount discovery, price history intelligence, and offer "
                "verification engine for UNFOUND Indian independent brands."
            ),
        },
        "servers": [{"url": "/api", "description": "Sale Radar REST API"}],
        "paths": {
            "/health": {
                "get": {
                    "summary": "Health and adapter diagnostics",
                    "responses": {"200": {"description": "Service operational"}},
                }
            },
            "/offers": {
                "get": {
                    "summary": "List ranked offers with filtering",
                    "parameters": [
                        {"name": "status", "in": "query", "schema": {"type": "string"}},
                        {"name": "category", "in": "query", "schema": {"type": "string"}},
                        {"name": "brand_id", "in": "query", "schema": {"type": "string"}},
                        {"name": "search", "in": "query", "schema": {"type": "string"}},
                        {"name": "flagged_only", "in": "query", "schema": {"type": "boolean"}},
                        {"name": "genuine_only", "in": "query", "schema": {"type": "boolean"}},
                        {
                            "name": "sort",
                            "in": "query",
                            "schema": {
                                "type": "string",
                                "enum": ["radar_score", "discount", "price_asc", "recent"],
                            },
                        },
                    ],
                    "responses": {"200": {"description": "List of offers"}},
                }
            },
            "/offers/{offer_id}": {
                "get": {
                    "summary": "Get full offer details and historical price observations",
                    "parameters": [
                        {"name": "offer_id", "in": "path", "required": True, "schema": {"type": "string"}}
                    ],
                    "responses": {
                        "200": {"description": "Offer with price history"},
                        "404": {"description": "Offer not found"},
                    },
                }
            },
            "/offers/{offer_id}/history": {
                "get": {
                    "summary": "Get historical price observations for an offer",
                    "parameters": [
                        {"name": "offer_id", "in": "path", "required": True, "schema": {"type": "string"}}
                    ],
                    "responses": {"200": {"description": "Observation list"}},
                }
            },
            "/offers/{offer_id}/verify": {
                "post": {
                    "summary": "Re-verify an individual offer against its official source",
                    "parameters": [
                        {"name": "offer_id", "in": "path", "required": True, "schema": {"type": "string"}}
                    ],
                    "responses": {"200": {"description": "Updated offer record"}},
                }
            },
            "/brands": {
                "get": {
                    "summary": "List verified Indian brands ingested from UNFOUND Intelligence Engine",
                    "responses": {"200": {"description": "Brand list"}},
                }
            },
            "/categories": {
                "get": {
                    "summary": "List product categories with active offer counts",
                    "responses": {"200": {"description": "Category counts"}},
                }
            },
            "/radar/summary": {
                "get": {
                    "summary": "Get aggregate radar metrics and latest scan status",
                    "responses": {"200": {"description": "Summary payload"}},
                }
            },
            "/radar/map-ready": {
                "get": {
                    "summary": "Get geo-clustered deal payload for future location-aware deal map",
                    "responses": {"200": {"description": "Geo-clustered Indian deal nodes"}},
                }
            },
            "/scans/latest": {
                "get": {
                    "summary": "Get latest verification scan run status",
                    "responses": {"200": {"description": "Latest scan record"}},
                }
            },
            "/scans/run": {
                "post": {
                    "summary": "Trigger an immediate verification scan cycle",
                    "responses": {"200": {"description": "Completed scan run summary"}},
                }
            },
            "/inspect-url": {
                "post": {
                    "summary": "Respectfully inspect an official product URL (robots.txt + JSON-LD/HTML)",
                    "responses": {"200": {"description": "Live extraction report"}},
                }
            },
        },
    }
