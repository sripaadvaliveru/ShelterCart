from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import algorithms, database

Emergency = Literal["Flood", "Cyclone", "Earthquake", "Heatwave", "Cold wave"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    emergency: Emergency
    categories: list[Text] = Field(default_factory=list)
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


class Outcome(BaseModel):
    found: bool
    pairIds: tuple[str, str] | None
    total: int | None
    comparisons: int


class Match(Outcome):
    products: tuple[Supply, Supply] | None
    matchId: str | None
    remaining: int | None


class Receipt(Search):
    matchId: str
    redeemedAt: datetime
    pairIds: tuple[str, str]
    total: int
    remaining: int
    updatedStock: tuple[Supply, Supply]


def search(path: Path, request: Search):
    rows = database.supplies(path, request.emergency, request.categories)
    data = algorithms.prepare(algorithms.Supply(p["id"], p["price"]) for p in rows)
    result = algorithms.brute_force(data, request.targetAmount)
    outcome = Outcome(found=result.found, pairIds=result.pair, total=result.total,
                      comparisons=result.comparisons)
    pair = None
    if result.found:
        selected = {p["id"]: p for p in rows if p["id"] in result.pair}
        pair = tuple(selected[key] for key in result.pair)
    return Match(**outcome.model_dump(), products=pair, matchId=str(uuid4()) if pair else None,
                 remaining=0 if pair else None)


def create_app(path: Path):
    pending: dict[str, tuple[Search, tuple[Supply, Supply]]] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.initialise(path)
        yield
        pending.clear()

    api = FastAPI(title="ShelterCart", lifespan=lifespan)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/supplies")
    def supplies(
        emergency: Emergency,
        categories: Annotated[list[Text] | None, Query()] = None,
    ) -> list[Supply]:
        return database.supplies(path, emergency, categories or [])

    @api.post("/match")
    def match(request: Search) -> Match:
        result = search(path, request)
        if result.matchId:
            pending[result.matchId] = (request, result.products)
        return result

    @api.post("/redeem")
    def redeem(request: Confirmation) -> Receipt:
        key = request.matchId
        try:
            receipt = database.redeem(path, key, pending.get(key))
        except database.StaleMatch:
            raise HTTPException(409, "Supplies changed. Search again before confirming.") from None
        if receipt is None:
            raise HTTPException(404, "Unknown match. Please run a fresh search.")
        pending.pop(key, None)
        return receipt

    return api


app = create_app(Path(__file__).with_name("sheltercart.sqlite3"))
