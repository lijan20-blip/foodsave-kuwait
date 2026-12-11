"""Generates database/schema.sqlite.sql, database/schema.postgres.sql, database/ER_DIAGRAM.md (Mermaid),
docs/api/openapi.json and docs/api/FoodSave-Kuwait.postman_collection.json from the live code."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402
from sqlalchemy.dialects import postgresql, sqlite  # noqa: E402
from app.db import Base  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
import app.models  # noqa: E402,F401

db = ROOT / "database"; db.mkdir(exist_ok=True)
for name, dialect in (("sqlite", sqlite.dialect()), ("postgres", postgresql.dialect())):
    out = [f"-- FoodSave Kuwait schema ({name}). Generated from backend/app/models.py — do not edit by hand.\n"
           "-- Money columns are INTEGER fils (1 KWD = 1000 fils). Timestamps are UTC.\n"]
    for t in Base.metadata.sorted_tables:
        out.append(str(CreateTable(t).compile(dialect=dialect)).strip() + ";\n")
        for ix in t.indexes:
            out.append(str(CreateIndex(ix).compile(dialect=dialect)).strip() + ";\n")
    (db / f"schema.{name}.sql").write_text("\n".join(out))

lines = ["# FoodSave Kuwait — Entity Relationship Diagram", "",
         f"{len(Base.metadata.tables)} tables. Generated from the SQLAlchemy models. Renders on GitHub (Mermaid).", "",
         "```mermaid", "erDiagram"]
for t in Base.metadata.sorted_tables:
    for fk in t.foreign_keys:
        lines.append(f"    {fk.column.table.name} ||--o{{ {t.name} : \"{fk.parent.name}\"")
for t in Base.metadata.sorted_tables:
    lines.append(f"    {t.name} {{")
    for c in t.columns:
        typ = c.type.__class__.__name__.lower()
        key = " PK" if c.primary_key else (" FK" if c.foreign_keys else "")
        lines.append(f"        {typ} {c.name}{key}")
    lines.append("    }")
lines.append("```")
(db / "ER_DIAGRAM.md").write_text("\n".join(lines) + "\n")

api = ROOT / "docs" / "api"; api.mkdir(parents=True, exist_ok=True)
spec = fastapi_app.openapi()
(api / "openapi.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False))
folders = {}
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        tag = (op.get("tags") or ["misc"])[0]
        req = {"method": method.upper(), "header": [{"key": "Authorization", "value": "Bearer {{token}}"},
                                                    {"key": "Content-Type", "value": "application/json"}],
               "url": {"raw": "{{base_url}}" + path, "host": ["{{base_url}}"], "path": [p for p in path.split("/") if p]}}
        body = op.get("requestBody", {}).get("content", {}).get("application/json")
        if body:
            req["body"] = {"mode": "raw", "raw": "{}", "options": {"raw": {"language": "json"}}}
        folders.setdefault(tag, []).append({"name": op.get("summary") or f"{method.upper()} {path}", "request": req})
coll = {"info": {"name": "FoodSave Kuwait API", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
                 "description": "Login via POST /api/v1/auth/login (demo: customer@demo.foodsave.kw / Demo@12345) and set {{token}}."},
        "variable": [{"key": "base_url", "value": "http://localhost:8000"}, {"key": "token", "value": ""}],
        "item": [{"name": k, "item": v} for k, v in folders.items()]}
(api / "FoodSave-Kuwait.postman_collection.json").write_text(json.dumps(coll, indent=2))
print("tables:", len(Base.metadata.tables), "endpoints:", sum(len(v) for v in spec["paths"].values()))
