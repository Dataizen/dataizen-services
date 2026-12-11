# -*- coding: utf-8 -*-
"""Service dtz-portraits : génération des portraits de territoires (phase 1).

API HTTP (FastAPI) modelée sur dtz-rag. Le moteur Python (pandas + openpyxl + SVG +
impression Chrome headless) vit dans le paquet `portraits`. Les données du territoire
sont montées en volume (PORTRAITS_DATA).

Routes :
    GET  /health                      sonde de vie
    POST /warm                        réveille le GPU de l'IA souveraine (best effort)
    GET  /                            picker (niveau + territoire) + bouton Générer
    GET  /portrait?niveau=&code=      portrait HTML (images servies en relatif)
    GET  /pdf?niveau=&code=           portrait en PDF (impression Chrome)
    GET  /carte/{couche}/{fichier}    image de carte (sert le volume data)
"""
import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response, FileResponse

from .portraits import config, referentiel, rendu, cartes, pdf, ia
from .portraits.serveur import _page_accueil

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("dtz-portraits")

app = FastAPI(title="dtz-portraits", docs_url="/docs")


@app.get("/health")
def health():
    niveaux = {n: len(referentiel.liste(n)) for n in config.NIVEAUX}
    return {"service": "dtz-portraits", "ok": True,
            "ia_active": config.IA_ACTIVE, "data": str(config.DATA), "territoires": niveaux}


@app.post("/warm")
def warm():
    """Déclenche le réveil du GPU de l'IA souveraine sans bloquer (cold-start OVH)."""
    ia.prechauffer()
    return {"warming": config.IA_ACTIVE}


@app.get("/ia/status")
def ia_status():
    """État de l'IA souveraine (pour la pastille et le bouton de la page d'accueil)."""
    return ia.statut()


@app.get("/", response_class=HTMLResponse)
def accueil():
    ia.prechauffer()  # réveille le GPU pendant que l'utilisateur choisit son territoire
    return _page_accueil()


def _resoudre(niveau, code):
    if niveau not in config.NIVEAUX:
        raise HTTPException(404, f"Niveau inconnu : {niveau}")
    if not any(str(it["code"]).strip() == str(code).strip() for it in referentiel.liste(niveau)):
        raise HTTPException(404, f"Territoire inconnu : {niveau}/{code}")


@app.get("/portrait", response_class=HTMLResponse)
def portrait(niveau: str, code: str):
    _resoudre(niveau, code)
    ia.prechauffer(detail=f"{referentiel.nom(niveau, code)} · {niveau}")  # chauffe + attribue /gpu
    return rendu.construire(niveau, code, mode="web")


@app.get("/pdf")
def portrait_pdf(niveau: str, code: str):
    _resoudre(niveau, code)
    nom = referentiel.nom(niveau, code)
    ia.prechauffer(detail=f"{nom} · {niveau}")
    html = rendu.construire(niveau, code, mode="pdf")
    out = config.SORTIE / f"Portrait_{niveau}_{code}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.html_vers_pdf(html, out)
    fn = f"Portrait_{niveau}_{code}_{nom}.pdf".replace("/", "-").replace(" ", "_")
    return FileResponse(str(out), media_type="application/pdf", filename=fn)


@app.get("/carte/{couche}/{fichier}")
def carte(couche: str, fichier: str):
    try:
        code, ext = fichier.rsplit(".", 1)
    except ValueError:
        raise HTTPException(400, "nom de fichier invalide")
    p = cartes.chemin(couche, code, ext)
    if p is None:
        raise HTTPException(404, "carte absente")
    mime = "image/jpeg" if ext.lower() in ("jpg", "jpeg") else "image/png"
    return Response(p.read_bytes(), media_type=mime, headers={"Cache-Control": "max-age=3600"})
