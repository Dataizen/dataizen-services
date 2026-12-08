"""Accès aux données sources et agrégation par territoire.

Chaque classeur de data/chiffres est à la maille commune (une ligne par commune
de BFC) avec quatre colonnes de rattachement : Code_EPCI, Code_SCOT, Code_TSF,
Code_DAT. La valeur d'un territoire = somme de l'indicateur sur ses communes.

C'est la transcription exacte des formules matricielles d'Extractions :
    SUMPRODUCT( source[col] * --(source[Code_<niveau>] == code) )
Validé au chiffre près contre les valeurs mises en cache par le classeur.
"""
from functools import lru_cache
import pandas as pd

from . import config


def _norm(x) -> str:
    """Normalise un code en texte comparable (200069052.0 -> '200069052')."""
    if x is None:
        return ""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x).strip()


@lru_cache(maxsize=None)
def charger(fichier: str, feuille: str | None = None) -> pd.DataFrame:
    """Charge un classeur source (mis en cache). `fichier` sans extension."""
    chemin = config.CHIFFRES / f"{fichier}.xlsx"
    kw = {"header": 0}
    if feuille is not None:
        kw["sheet_name"] = feuille
    df = pd.read_excel(chemin, **kw)
    return df


def communes(fichier: str, feuille: str, niveau: str, code: str) -> pd.DataFrame:
    """Sous-ensemble des lignes (communes) rattachées au territoire (niveau, code)."""
    df = charger(fichier, feuille)
    colonne = config.NIVEAU_VERS_COLONNE[niveau]
    if colonne not in df.columns:
        # tolérance : les 4 premières colonnes sont toujours les codes, dans l'ordre
        colonne = df.columns[config.NIVEAUX.index(niveau)]
    masque = df[colonne].map(_norm) == _norm(code)
    return df[masque]


def code_dat(niveau: str, code: str) -> str | None:
    """Code DAT (maille TEA) du territoire courant, pour les cartes servies à cette maille
    (ex. couche 'commerce' de Eco3, variante Pilotage!F9 du classeur). Pour un EPCI : le DAT
    auquel il appartient ; pour le niveau TEA : le code lui-même."""
    if niveau == "TEA":
        return _norm(code)
    df = charger("part_empl_prod")
    colonne = config.NIVEAU_VERS_COLONNE[niveau]
    if colonne not in df.columns:
        colonne = df.columns[config.NIVEAUX.index(niveau)]
    sel = df[df[colonne].map(_norm) == _norm(code)]
    if len(sel):
        return _norm(sel.iloc[0]["Code_DAT"])
    return None


def somme(fichier: str, feuille: str, niveau: str, code: str, colonnes) -> list[float]:
    """Somme d'une liste de colonnes (par nom ou index entier) sur le territoire."""
    sub = communes(fichier, feuille, niveau, code)
    res = []
    for col in colonnes:
        serie = sub.iloc[:, col] if isinstance(col, int) else sub[col]
        res.append(float(pd.to_numeric(serie, errors="coerce").sum()))
    return res
