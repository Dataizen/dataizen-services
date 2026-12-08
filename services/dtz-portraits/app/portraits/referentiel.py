"""Référentiel des territoires (code <-> nom) par niveau.

Extrait une fois des feuilles EPCI / SCoT / TSF / TEA du classeur vers
data/referentiel_territoires.json, pour ne plus dépendre du fichier client.
"""
import json
from functools import lru_cache

from . import config


@lru_cache(maxsize=1)
def _ref() -> dict:
    return json.loads(config.REFERENTIEL.read_text(encoding="utf-8"))


def liste(niveau: str) -> list[dict]:
    return _ref()[niveau]


def nom(niveau: str, code: str) -> str:
    c = str(code).strip()
    for item in liste(niveau):
        if str(item["code"]).strip() == c:
            return item["nom"]
    return c


def code_depuis_nom(niveau: str, nom_cherche: str) -> str | None:
    n = nom_cherche.strip().lower()
    for item in liste(niveau):
        if (item["nom"] or "").strip().lower() == n:
            return str(item["code"]).strip()
    return None
