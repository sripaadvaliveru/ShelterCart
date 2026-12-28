import csv
import logging
import os
import sqlite3
import psycopg
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4
from datetime import datetime

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import access, algorithms, database, lab

Emergency = Literal["Flood", "Cyclone", "Earthquake", "Heatwave", "Cold wave"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    emergency: Emergency
    categories: list[Text] = Field(default_factory=list)
    example: bool = Field(default=False, strict=True)
    kitsOnly: bool = Field(default=False, strict=True)
    targetAmount: int = Field(strict=True, gt=0, le=2**63 - 1)


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    matchId: Text


class Supply(BaseModel):
    id: str
    name: str
    category: str
    price: int
    quantity: int
    contents: list[str] = Field(default_factory=list, description="Components of one prepacked item.")


class InventoryItem(Supply):
    emergencies: list[str]


class Outcome(BaseModel):
    found: bool
    pairIds: tuple[str, str] | None
    total: int | None
    comparisons: int


class Match(Outcome):
    products: tuple[Supply, Supply] | None
    matchId: str | None
    remaining: int | None


class Trace(Outcome):
    targetAmount: int
    products: list[Supply]
    steps: tuple[algorithms.Step, ...]


class Receipt(Search):
    matchId: str
    redeemedAt: datetime
    pairIds: tuple[str, str]
    total: int
    remaining: int
    updatedStock: tuple[Supply, Supply]


def search(path: Path, request: Search, *, trace=False):
    rows = database.supplies(path, request.emergency, request.categories, request.example, request.kitsOnly)
    if trace and len(rows) > 100:
        raise HTTPException(422, "Trace supports up to 100 eligible supplies. Narrow the filters.")
    data = algorithms.Catalogue.from_sorted_stock(rows)
    result = algorithms.two_pointer(data, request.targetAmount, trace=trace)
    outcome = Outcome(found=result.found, pairIds=result.pair, total=result.total,
                      comparisons=result.comparisons)
    if trace:
        return Trace(**outcome.model_dump(), targetAmount=request.targetAmount,
                     products=rows, steps=result.steps)
    pair = None
    if result.found:
        selected = {p["id"]: p for p in rows if p["id"] in result.pair}
        pair = tuple(selected[key] for key in result.pair)
    return Match(**outcome.model_dump(), products=pair, matchId=str(uuid4()) if pair else None,
                 remaining=0 if pair else None)


def create_app(path: Path | str, benchmark_results: Path | None = None, *, protected=False):
    pending: dict[tuple[str, str], tuple[Search, tuple[Supply, Supply]]] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if protected and not isinstance(path, str):
            raise RuntimeError("Protected deployment requires PostgreSQL")
        if isinstance(path, str) and (protected or os.getenv("RENDER")):
            with database.connect(path) as db:
                access.install(db)
        database.initialise(path)
        if benchmark_results is not None:
            from benchmarks.report import import_bundle

            try:
                import_bundle(benchmark_results, path)
            except (OSError, csv.Error, ValueError, TypeError, KeyError, IndexError,
                    OverflowError, sqlite3.Error, psycopg.Error) as exc:
                logging.getLogger(__name__).warning("Skipping bundled benchmarks: %s", exc)
        yield
        pending.clear()

    api = FastAPI(title="ShelterCart", lifespan=lifespan, description=(
        "Simulated sponsored relief programme. Each voucher covers one unit each of exactly "
        "two distinct eligible products whose prices total the voucher value. A kit counts as "
        "one product. No match leaves stock unchanged and calls for volunteer assistance."
    ))

    @api.middleware("http")
    async def demo_scope(request, call_next):
        scope = None if protected else "public"
        # Test clients can select only an existing, expiring isolated workspace.
        isolated = request.headers.get("x-demo-workspace")
        key = isolated or (request.headers.get("x-volunteer-key") if protected else None)
        if key and isinstance(path, str):
            scope = await run_in_threadpool(access.resolve, path, key)
            if not scope or (isolated and scope == "public"):
                return JSONResponse({"detail": "Invalid or expired volunteer key."},
                                    status_code=403, headers={"Cache-Control": "no-store"})
        token = access.workspace.set(scope)
        try:
            response = await call_next(request)
            response.headers["Cache-Control"] = "private, no-store"
            response.headers.append("Vary", "X-Volunteer-Key")
            return response
        finally:
            access.workspace.reset(token)

    def volunteer():
        scope = access.workspace.get()
        if not scope:
            raise HTTPException(403, "Volunteer access required.")
        return scope

    @api.get("/access")
    def permissions():
        scope = access.workspace.get()
        return {"canRedeem": bool(scope), "protected": protected,
                "isolated": scope not in (None, "public")}

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/supplies")
    def supplies(
        emergency: Emergency,
        example: bool = False,
        kitsOnly: bool = False,
        categories: Annotated[list[Text] | None, Query()] = None,
    ) -> list[Supply]:
        return database.supplies(path, emergency, categories or [], example, kitsOnly)

    @api.post("/match")
    def match(request: Search) -> Match:
        result = search(path, request)
        scope = access.workspace.get()
        if result.matchId and scope:
            if len(pending) >= 2048:
                pending.pop(next(iter(pending)), None)
            pending[scope, result.matchId] = (request, result.products)
        return result

    @api.get("/inventory")
    def inventory() -> list[InventoryItem]:
        return database.inventory(path)

    @api.get("/redemptions")
    def redemptions() -> list[Receipt]:
        volunteer()
        return database.receipts(path)

    @api.post("/trace")
    def trace(request: Search) -> Trace:
        return search(path, request, trace=True)

    @api.post("/lab/trace")
    def lab_trace(request: Search, method: Literal["pointer", "naive", "frequency"],
                  duplicates: bool = False):
        if duplicates:
            rows = [dict(id=chr(65+i), price=price, name=f"Sample {chr(65+i)}",
                         category="Example", quantity=1, contents=[])
                    for i, price in enumerate((100, 100, 300, 500, 500, 500))]
        else:
            rows = database.supplies(path, request.emergency, request.categories,
                                     request.example, request.kitsOnly)
        if len(rows) > 100:
            raise HTTPException(422, "Narrow filters to 100 products or fewer.")
        try:
            return lab.replay(rows, request.targetAmount, method)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @api.get("/lab/benchmarks")
    def lab_benchmarks():
        try:
            return lab.study()
        except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
            raise HTTPException(503, "Three-way results unavailable. Retry or select the original study.") from exc

    @api.post("/redeem")
    def redeem(request: Confirmation) -> Receipt:
        scope = volunteer()
        key = request.matchId
        try:
            receipt = database.redeem(path, key, pending.get((scope, key)))
        except database.StaleMatch:
            raise HTTPException(409, "Supplies changed. Search again before confirming.") from None
        if receipt is None:
            raise HTTPException(404, "Unknown match. Please run a fresh search.")
        pending.pop((scope, key), None)
        return receipt

    @api.get("/benchmarks")
    def benchmarks():
        token = access.workspace.set(None)
        try:
            return database.benchmarks(path)
        finally:
            access.workspace.reset(token)

    return api


load_dotenv(Path(__file__).resolve().parents[1] / ".env.local", override=False)
app = create_app(
    os.environ["DATABASE_URL"] if "DATABASE_URL" in os.environ else
    Path(os.environ.get("SHELTERCART_DB", Path(__file__).with_name("sheltercart.sqlite3"))),
    Path(__file__).resolve().parent.parent / "benchmarks" / "results",
    protected=("DATABASE_URL" in os.environ or "RENDER" in os.environ)
    and os.getenv("SHELTERCART_PUBLIC_DEMO") != "true",
)
