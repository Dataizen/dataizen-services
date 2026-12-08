"""Résolution des cartes pré-rendues par l'atlas QGIS.

Une image par territoire et par couche, nommée <code>.<ext> dans data/cartes/_couches/<couche>.
Reproduit la logique de Pilotage!F8 (png), F9 (variante DAT) et F10 (jpg, etudelbc).
"""
import base64
from . import config

# Catalogue des 21 cartes insérées par la macro Actualiser_Images :
# page -> liste de (couche, extension, zone de cellules). Couches et zones repris du VBA.
CATALOGUE = {
    "Pop1": [("Evolpop0920", "png", "J7:M21"), ("proj_demo_2050", "png", "D26:M34")],
    "Pop2": [("pic_pop", "png", "F22:J35")],
    "Eco2": [("diffpop", "png", "E7:I20")],
    "Eco3": [("richfix", "png", "E8:I22"), ("commerce", "png", "D28:M34")],
    "Arm1": [("EIPD09_21", "png", "E23:G34"), ("EIPE09_21", "png", "K23:M34")],
    "Lgt1": [("lgtssoccup", "png", "L6:M20"), ("tensionlgt", "png", "E25:K35")],
    "Lgt2": [("etudelbc", "jpg", "D9:M32")],   # dans data/images
    "Env1": [("etiage", "png", "E8:H18"), ("GES_hab", "png", "J8:L18"), ("Eau", "png", "J24:M35")],
    "Env2": [("chaleur_diurne", "png", "E7:G15"), ("jchaudes", "png", "E22:G30"),
             ("solssecs", "png", "I7:M23"), ("precip", "png", "K27:M35")],
    "Mob1": [("dpladult", "png", "K8:M18"), ("fluxpartant", "png", "E7:I24"), ("partcarb", "png", "J26:L35")],
}


def web_url(couche: str, code: str, ext: str = "png"):
    """URL relative servie par le serveur web (lien portable, pas de chemin absolu)."""
    return f"carte/{couche}/{code}.{ext}" if chemin(couche, code, ext) else None

# Couches servies depuis data/images (3_sources_images) plutôt que data/cartes.
COUCHES_IMAGES = {"etudelbc"}

# Couches servies à la maille DAT (TEA) : l'image est nommée par code DAT, pas EPCI
# (variante Pilotage!F9 du classeur). Ex. le bloc 5 de Eco3 (commerce GMS 1981/2021).
COUCHES_DAT = {"commerce"}


def chemin(couche: str, code: str, ext: str = "png"):
    base = config.IMAGES if couche in COUCHES_IMAGES else config.CARTES
    p = base / couche / f"{code}.{ext}"
    return p if p.exists() else None


def url(couche: str, code: str, ext: str = "png"):
    """URL file:// absolue de la carte (HTML léger, pleine résolution conservée)."""
    from urllib.parse import quote
    p = chemin(couche, code, ext)
    return "file://" + quote(str(p)) if p is not None else None


def data_uri(couche: str, code: str, ext: str = "png"):
    """Renvoie l'image en data URI (pour un HTML autonome, imprimable sans accès disque)."""
    p = chemin(couche, code, ext)
    if p is None:
        return None
    mime = "image/jpeg" if ext.lower() in ("jpg", "jpeg") else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"
