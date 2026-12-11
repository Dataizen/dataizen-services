"""Chemins et constantes du générateur de portraits de territoires (phase 1).

Service dtz-portraits. Le CODE est générique ; les DONNÉES (chiffres, cartes,
référentiel du territoire client) vivent dans un volume monté, pointé par la
variable d'environnement PORTRAITS_DATA (ex. /data/portraits en conteneur).
À défaut, on retombe sur <racine du service>/data (pratique en développement).
Aucune dépendance au classeur Doc_territoire.xlsm à l'exécution.
"""
import os
from pathlib import Path

# Racine du service (services/dtz-portraits en dépôt, /srv/dtz-portraits en conteneur).
RACINE = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("PORTRAITS_DATA") or (RACINE / "data")).resolve()

CHIFFRES = DATA / "chiffres"                 # 2_sources_chiffres : un xlsx par bloc
CARTES = DATA / "cartes" / "_couches"        # 1_sources_cartes : un dossier par couche
IMAGES = DATA / "images"                     # 3_sources_images (etudelbc...)
REFERENTIEL = DATA / "referentiel_territoires.json"
LAYOUT = DATA / "layout_textboxes.json"
LAYOUT_CARDS = DATA / "layout_cards.json"
_GAB = Path(__file__).resolve().parent / "gabarit"
LOGO = _GAB / "logo_bfc.png"              # pastille ICI 2050 (en-tête des pages)
LOGO_REGION = _GAB / "logo_region.jpeg"   # logo noir RÉGION BFC (couverture)
INFOG_ECO1 = _GAB / "infographie_eco1_contenu.png"  # schéma PRODUIRE/CAPTER/FIXER recadré sur le contenu (sans chiffres)
SORTIE = Path(os.environ.get("PORTRAITS_OUT") or (RACINE / "out")).resolve()

# Niveau de territoire choisi -> nom de la colonne code dans les fichiers sources.
# (reproduit Extractions!D2 = LOOKUP(Pilotage!B4, {EPCI,SCOT,TEA,TSF}, {Code_EPCI,Code_SCOT,Code_DAT,Code_TSF}))
NIVEAU_VERS_COLONNE = {
    "EPCI": "Code_EPCI",
    "SCoT": "Code_SCOT",
    "TSF": "Code_TSF",
    "TEA": "Code_DAT",
}
NIVEAUX = list(NIVEAU_VERS_COLONNE.keys())

# Navigateur pour l'export PDF (impression HTML fidèle, A4 paysage).
# En conteneur : chromium (/usr/bin/chromium). En dev macOS : Google Chrome.
def _chrome_defaut():
    for c in ("/usr/bin/chromium", "/usr/bin/chromium-browser",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if Path(c).exists():
            return c
    return "/usr/bin/chromium"
CHROME = os.environ.get("PORTRAITS_CHROME") or _chrome_defaut()

# IA souveraine Dataizen (remplace l'appel Gemini du classeur).
# Chat via le proxy ollama du gpu-controller (comme dtz-rag) : seul moyen fiable
# d'avoir un `content` non vide avec qwen3.5 (think=false). Le GPU peut être
# ENDORMI (cold-start OVH 1 à 3 min) : on gère le réveil (voir ia.py).
# Rien en dur : tout par variables d'environnement. Non configuré -> repli déterministe.
OLLAMA_URL = (os.environ.get("OLLAMA_URL") or "").rstrip("/")   # ex. http://10.2.2.1:8111/gpu/proxy
# Statut du gpu-controller (dérivé de OLLAMA_URL : .../gpu/proxy -> .../gpu/status).
IA_STATUS_URL = (OLLAMA_URL[:-len("/gpu/proxy")] + "/gpu/status"
                 if OLLAMA_URL.endswith("/gpu/proxy") else "")
IA_MODELE = os.environ.get("RAG_CHAT_MODEL", "qwen3.5:35b")
IA_LANG = os.environ.get("PORTAL_LANG", "fr")        # langue de l'instance (fr/pt/en/da)
IA_ACTIVE = bool(OLLAMA_URL)                          # True seulement si l'endpoint chat est configuré
# Budget d'attente du réveil GPU avant de retomber sur le repli déterministe (secondes).
IA_WAIT_S = int(os.environ.get("PORTRAITS_IA_WAIT_S", "120"))
# Budget d'attente pour la reformulation éditoriale des narratifs value-dépendants
# (mobilités, GES, richesse...). Plus court que IA_WAIT_S : ces blocs sont nombreux et le
# GPU est déjà réveillé par le commentaire démographique ; en cas de GPU froid, on retombe
# vite sur la formule déterministe plutôt que d'attendre à chaque bloc (cf. rendu._edito).
IA_EDITO_WAIT_S = int(os.environ.get("PORTRAITS_IA_EDITO_WAIT_S", "25"))

# Signalement des sollicitations GPU à dtz-rag, pour la page /gpu de la forge.
# dtz-portraits parle au gpu-controller EN DIRECT : sans ce signalement, ses réveils
# comptent dans la durée d'allumage mais n'apparaissent pas dans la liste des raisons
# (seules celles qui passent par dtz-rag y figurent). Best effort, jamais bloquant.
# Non configuré (URL ou jeton absent) -> on ne signale pas, le reste fonctionne.
RAG_URL = (os.environ.get("RAG_INTERNAL_URL") or "").rstrip("/")   # ex. http://dtz-rag:8000
RAG_EVENT_URL = (RAG_URL + "/gpu/event") if RAG_URL else ""
RAG_WEBHOOK_TOKEN = os.environ.get("RAG_WEBHOOK_TOKEN", "")
INSTANCE_NAME = os.environ.get("INSTANCE_NAME", "")               # instance d'origine (attribution)

# Palette reprise à l'identique du classeur (VBA + remplissages de cellules).
COULEURS = {
    "bleu_nuit": "#0D2D52",     # bande thématique (FF0D2D52)
    "fond": "#F1F2F2",          # fond des encarts (FFF1F2F2)
    "hausse": "#DC2626",        # RGB(220,38,38)
    "baisse": "#2563EB",        # RGB(37,99,235)
    "stable": "#000000",
    "waffle": ["#FFD91D", "#FF914D", "#C63391", "#0D2D52"],  # 255,217,29 / 255,145,77 / 198,51,145 / 13,45,82
}
