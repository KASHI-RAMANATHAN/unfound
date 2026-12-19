# OpenAPI specification

When the server is running:

```bash
curl -o docs/openapi.json http://localhost:8000/openapi.json
```

Or open http://localhost:8000/docs for interactive Swagger UI.

The live OpenAPI document is the source of truth for request/response schemas generated from the FastAPI route definitions and Pydantic models.
