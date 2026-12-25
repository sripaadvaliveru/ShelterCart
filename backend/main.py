from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query
from pydantic import BaseModel

from . import database


class Supply(BaseModel):
    id: str
    name: str
    category: str
    price: int
    quantity: int


def create_app(path: Path):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.initialise(path)
        yield

    api = FastAPI(title="ShelterCart", lifespan=lifespan)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/supplies")
    def supplies(
        emergency: Literal["Flood", "Cyclone", "Earthquake", "Heatwave", "Cold wave"],
        categories: Annotated[list[str] | None, Query()] = None,
    ) -> list[Supply]:
        return database.supplies(path, emergency, categories or [])

    return api


app = create_app(Path(__file__).with_name("sheltercart.sqlite3"))
