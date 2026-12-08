"""Assemblage du portrait : 13 pages A4, données + cartes + graphiques -> HTML.

Chaque page superpose deux couches sur la grille 14x36 (zone utile A1:N36 du classeur) :

  1. couche TEXTE (`data/layout_textboxes.json`) : titres de rubrique, sources,
     pastilles numérotées, légendes et valeurs, relevés tels quels dans les
     dessins du classeur (ancrage cellule). C'est la couche de référence pour
     obtenir un rendu identique.
  2. couche DONNÉES : cartes (placées aux zones VBA de cartes.CATALOGUE),
     graphiques SVG reconstruits et tableaux, calculés pour le territoire.

Mode "web" : images servies en relatif ; mode "pdf" : images en file://.
"""
import json
import re
from datetime import date
from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import config, indicateurs, cartes, charts, referentiel, ia, sources

_GAB = config.RACINE / "app" / "portraits" / "gabarit"
_env = Environment(loader=FileSystemLoader(str(_GAB)),
                   autoescape=select_autoescape(["html", "xml", "j2"]))

BANDES = {
    "Pop1": "POPULATION", "Pop2": "POPULATION",
    "Eco1": "ECONOMIE", "Eco2": "ECONOMIE", "Eco3": "ECONOMIE",
    "Arm1": "ARMATURE / CENTRALITES", "Fon1": "FONCIER",
    "Lgt1": "LOGEMENT", "Lgt2": "LOGEMENT",
    "Env1": "PROSPECTIVE ENVIRONNEMENT", "Env2": "PROSPECTIVE ENVIRONNEMENT",
    "Mob1": "MOBILITES",
}
ORDRE = ["Garde", "Pop1", "Pop2", "Eco1", "Eco2", "Eco3", "Arm1", "Fon1",
         "Lgt1", "Lgt2", "Env1", "Env2", "Mob1"]

# Couche texte relevée des dessins (titres, sources, légendes, valeurs Belfort).
with open(config.LAYOUT, encoding="utf-8") as _f:
    LAYOUT = json.load(_f)

# Cartes blanches de fond, une par bloc (rectangles arrondis du classeur).
try:
    with open(config.LAYOUT_CARDS, encoding="utf-8") as _f:
        CARTES_FOND = json.load(_f)
except FileNotFoundError:
    CARTES_FOND = {}

# Logos / images en data URI (HTML autonome, imprimable sans accès disque).
def _img_uri(chemin, mime="image/png"):
    import base64
    try:
        b = chemin.read_bytes()
    except OSError:
        return None
    return f"data:{mime};base64," + base64.b64encode(b).decode("ascii")

LOGO_URI = _img_uri(config.LOGO)                              # pastille ICI 2050 (en-tête)
LOGO_REGION_URI = _img_uri(config.LOGO_REGION, "image/jpeg")  # logo noir RÉGION BFC (couverture)
INFOG_ECO1_URI = _img_uri(config.INFOG_ECO1)                 # schéma PRODUIRE/CAPTER/FIXER


def _fmt(v):
    return f"{int(round(v)):,}".replace(",", " ")


def _eur(v):
    if abs(v) >= 1e6:
        return f"{v/1e6:,.0f} M€".replace(",", " ")
    return f"{_fmt(v)} €"


def _col(lettre):
    n = 0
    for c in lettre:
        n = n * 26 + (ord(c) - 64)
    return n


def _zone_grid(zone):
    """'J7:M21' -> style grid A4 (colonnes et lignes, bornes de fin exclusives)."""
    a, b = zone.split(":")
    ca, ra = re.match(r"([A-Z]+)(\d+)", a).groups()
    cb, rb = re.match(r"([A-Z]+)(\d+)", b).groups()
    return (f"grid-column:{_col(ca)}/{_col(cb)+1}; grid-row:{int(ra)}/{int(rb)+1};")


def _box_grid(box):
    """from/to 0-based [col,row] (ancrage cellule xdr) -> style grid A4."""
    c0, r0 = box["from"]
    c1, r1 = box["to"]
    return f"grid-column:{c0+1}/{max(c1, c0)+2}; grid-row:{r0+1}/{max(r1, r0)+2};"


# --- Couche texte -------------------------------------------------------------

def _rendu_texte(txt):
    """Rend le texte d'une textbox : la/les lignes 'SOURCE : ...' en petit italique."""
    import html as _h
    lignes = txt.split("\n")
    # Dès qu'une ligne « SOURCE : ... » apparaît, elle ET les lignes suivantes (la source se
    # poursuit parfois sur 2 lignes dans le relevé, ex. « ...DRIAS \nTRACC DREAL (2026) ») forment
    # le sous-titre cyan. On les regroupe dans UN SEUL span (sauts internes <br>) : des spans
    # séparés par <br> créeraient une ligne vide fantôme (hauteur de ligne du parent). Sans ce
    # regroupement, la continuation s'afficherait aussi en bleu nuit (style titre).
    titre, source = [], []
    for ln in lignes:
        if source or ln.strip().upper().startswith("SOURCE"):
            source.append(_h.escape(ln.rstrip()))
        else:
            titre.append(_h.escape(ln))
    out = list(titre)
    if source:
        out.append(f'<span class="tb-src">{"<br>".join(source)}</span>')
    return "<br>".join(out)


# Taille (pt) des titres de rubrique, calée sur le gabarit cible (~1,25x le 8pt du classeur).
_TITRE_PT = 10.0

# Textes de la couche textboxes qu'un contenu de page redessine lui-même.
_TB_SUPPRIMES = {
    "Pop2": {
        "Période au cours de laquelle a eu lieu le pic de population communale",
        "Communes généralement agricoles",
        "Communes généralement industrielles",
        "Communes généralement urbaines, frontalières ou périurbaines",
        # Années, totaux et légende des classes : désormais intégrés au graphe de
        # structure (charts.structure_age), supprimés de la couche texte pour éviter
        # le doublon et le chevauchement de la pyramide.
        "En 1990", "En 2022", "En 2050",
        "Moins de 25 ans", "25 à 64 ans", "65 ans et plus",
    },
    "Arm1": {
        # légende technique du gabarit (absente de la cible) : l'infographie des centralités
        # (charts.tableau_centralites) porte déjà ses propres libellés.
        "Répartition des centres selon leur catégorie en 2020 (évolution 1980-2020)",
    },
    "Fon1": {
        # titres d'axe du bilan ZAN : désormais dessinés DANS le graphe (charts.zan_bilan),
        # calés juste au-dessus de chaque ordonnée, pour qu'ils en soient proches.
        "Consommation\nannuelle en ha",
        "Consommation\ncumulée en ha",
    },
}


def _blocs_textboxes(page):
    blocs = []
    # Ajustements géométriques (respiration) PRÉ-appliqués aux boîtes : on repositionne avant de
    # calculer les ancrages badges/titres, sinon déplacer un titre désynchronise son badge (le
    # badge se recalerait sur l'ancienne position du titre). "fixe" : conserve la grid-column
    # donnée sans réalignement ; "pad" : retrait gauche ; "padr" : retrait DROIT (garde le texte
    # dans une carte dont le fond est rétréci par une marge droite) ; "haut" : calage en haut.
    def _ajuste(b):
        for _ov in _TB_GEOM_AJUST.get(page, ()):
            if b["text"].strip().startswith(_ov["txt"]):
                return {**b, "from": _ov["from"], "to": _ov["to"],
                        "_fixe": _ov.get("fixe", False), "_pad": _ov.get("pad", ""),
                        "_padr": _ov.get("padr", ""), "_haut": _ov.get("haut", False)}
        return b
    items = [_ajuste(b) for b in LAYOUT.get(page, [])]
    # Ancrage des pastilles numérotées (chiffre, grande taille) : [col, row] 0-based. Sert à
    # caler le début des titres de rubrique sur la colonne de LEUR badge (certains titres du
    # classeur démarrent une colonne trop à droite, ex. « 2 PROJECTIONS... » de Pop1).
    badges = [b["from"] for b in items
              if b["text"].strip().isdigit() and (b.get("sz") or 8) >= 18]
    titres = [b["from"] for b in items if b.get("color") == "1EBADF"]
    for b in items:
        txt = b["text"]
        _fixe = b.get("_fixe", False)
        _pad = b.get("_pad", "")
        _padr = b.get("_padr", "")
        _haut = b.get("_haut", False)
        sz = b.get("sz") or 8
        # Textes redessinés par la couche données (ex. légende des pics de population Pop2,
        # rendue comme un bloc unique carré+période+description pour un appariement correct).
        if txt.strip() in _TB_SUPPRIMES.get(page, ()):
            continue
        # Pastille numérotée : un chiffre, grande taille -> cercle bleu (comme le classeur).
        # Calée sur la LIGNE de son titre : certains titres sont une ligne plus bas que le
        # badge (ex. badge 3), d'autres sur la même ligne (ex. badge 4 « ANNEE DU PIC »). Un
        # décalage fixe casserait l'un ou l'autre, donc on aligne le haut du chiffre sur le titre.
        if txt.strip().isdigit() and sz >= 18:
            grille = _box_grid(b)
            bc, br = b["from"]
            cand = [tr for tc, tr in titres if abs(tr - br) <= 2 and tc >= bc]
            if cand and not _fixe:
                tr = min(cand, key=lambda r: abs(r - br))
                grille = re.sub(r"grid-row:\d+/", f"grid-row:{tr + 1}/", grille)
            blocs.append({"classe": "tb tb-badge", "style": grille + _pad,
                          "html": f'<span class="num">{txt.strip()}</span>'})
            continue
        # Valeur figée du classeur (petit nombre nu, ex. effectifs d'âge Pop2 relevés
        # pour Belfort) : on ne la rend PAS, elle est redessinée par le graphique du
        # territoire courant. Sinon tous les territoires afficheraient les chiffres de Belfort.
        _nu = txt.strip().replace(" ", "").replace("\xa0", "").replace(".", "").replace(",", "")
        if sz < 18 and _nu.isdigit():
            continue
        col = f"#{b['color']}" if b.get("color") else "#111"
        al = {"ctr": "center", "r": "right", "l": "left"}.get(b.get("align"), "left")
        poids = "bold" if b.get("bold") else "normal"
        # un titre de rubrique (repéré par la couleur cyan du classeur) : dans le gabarit
        # cible, le TITRE est en bleu nuit (#0D2D52) et c'est le SOUS-TITRE « SOURCE : ... »
        # qui est cyan (voir .tb-src). Retrait à gauche pour dégager la pastille numérotée
        # (même colonne), et calage en haut de cellule (évite le recouvrement « BILAN ZAN »).
        est_titre = b.get("color") == "1EBADF"
        grille = _box_grid(b)
        if est_titre:
            col, poids = "#0D2D52", "bold"
            sz = _TITRE_PT                      # titres de rubrique à la taille du gabarit cible
            # cale le début du titre sur la colonne de SON badge : le plus proche à gauche (max),
            # sinon deux rubriques sur la même ligne (ex. Arm1 blocs 1 et 2) voient leur titre se
            # caler sur le badge le plus à gauche et se superposer.
            r0, c0 = b["from"][1], b["from"][0]
            cand = [bc for bc, br in badges if abs(br - r0) <= 2 and bc <= c0]
            if cand and not _fixe:
                grille = re.sub(r"grid-column:\d+/", f"grid-column:{max(cand) + 1}/", grille)
        # Respiration à gauche dans la carte blanche (règle générale) : le texte n'est pas collé
        # au bord ; les titres gardent un retrait plus grand pour dégager la pastille numérotée.
        pad = "padding-left:30px;" if est_titre else "padding-left:11px;"
        classe = "tb tb-titre" if est_titre else "tb"
        # "haut" : cale le texte en haut de sa boîte (sinon .tb centre verticalement, ce qui fait
        # flotter un paragraphe au milieu d'une boîte haute, ex. le narratif Fon1 bloc 1).
        haut_css = "justify-content:flex-start;" if _haut else ""
        style = (grille + _pad + _padr + haut_css +
                 f"font-size:{sz}pt; color:{col}; font-weight:{poids}; text-align:{al};{pad}")
        blocs.append({"classe": classe, "style": style, "html": _rendu_texte(txt)})
    return blocs


def _carte_src(couche, code, ext, mode):
    return cartes.web_url(couche, code, ext) if mode == "web" else cartes.url(couche, code, ext)


# Zones de cartes réajustées par page (mêmes index que cartes.CATALOGUE) : recadre certaines
# cartes pour coller à la cible (ex. Arm1 : les 2 cartes du bas élargies et symétriques, cols
# 4-7 et 11-14, texte réduit au centre cols 8-10).
_CARTES_AJUST = {
    # bloc 3 : les 2 cartes (4960x3968, ratio 1.25) rendues à TAILLE ÉGALE. Astuce : donner à
    # chaque zone une largeur suffisante (>= ~435px) pour que ce soit la HAUTEUR (12 lignes,
    # identique des deux côtés) qui limite object-fit:contain -> même taille rendue. Carte gauche
    # D-H (cols 4-8), carte droite K-M (cols 11-13), texte centré au milieu (cols 9-10).
    "Arm1": ["D23:H34", "K23:M34"],
    # Lgt1 : [0] carte de sous-occupation DANS le bloc pleine largeur, en haut à droite, agrandie
    # (cols 10-13, rows 5-18) ; [1] carte de tension Leboncoin décalée un peu à gauche et en haut.
    "Lgt1": ["J5:M18", "D24:J34"],
    # Lgt2 : infographie pleine page CREDOC/Leboncoin (etudelbc, 16:9). On maximise l'image pour
    # qu'elle colle aux bords de la carte blanche : pleine largeur (cols 4-13) et de juste sous le
    # titre (row 8) jusqu'au bas de la carte (row 36). object-fit:contain la centre sans la déformer.
    "Lgt2": ["D8:M36"],
    # Mob1 : on raccourcit la carte dpladult (bloc 2) en hauteur pour dégager, SOUS elle, la place
    # du narratif « déplacements par adulte » (reproduit de la formule H206). fluxpartant et partcarb
    # gardent leur zone du CATALOGUE (seul l'index 0 = dpladult est surchargé).
    "Mob1": ["K9:M16"],
}


def _blocs_cartes(page, niveau, code, mode):
    blocs = []
    zones_ajust = _CARTES_AJUST.get(page)
    for i, (couche, ext, zone) in enumerate(cartes.CATALOGUE.get(page, [])):
        if zones_ajust and i < len(zones_ajust):
            zone = zones_ajust[i]
        # Certaines couches sont servies à la maille DAT (image nommée par code DAT).
        cle = code
        if couche in cartes.COUCHES_DAT:
            cle = sources.code_dat(niveau, code) or code
        src = _carte_src(couche, cle, ext, mode)
        inner = (f'<img src="{src}" alt="{couche}">' if src
                 else '<span class="manquante">Donnée cartographique non disponible pour ce territoire</span>')
        blocs.append({"classe": "carte", "style": _zone_grid(zone), "html": inner})
    return blocs


# Ajustement des cartes de fond par page : les formes arrondies du classeur Excel laissent
# une respiration entre blocs empilés même quand leurs ancrages de cellules se touchent. On
# raccourcit donc le bas de la carte haute pour recréer ce blanc (≈ 1 ligne), cohérent avec
# les marges haut/bas de la page. Clé = page ; valeur = liste de cartes {from, to} de
# remplacement (dans l'ordre du fichier layout_cards.json).
_CARTES_FOND_AJUST = {
    "Pop2": [
        {"from": [3, 18], "to": [12, 34]},   # bloc 4 (bas) : inchangé
        {"from": [3, 4], "to": [12, 16]},    # bloc 3 (haut) : bas remonté d'1 ligne -> gouttière
    ],
    # Règle générale de respiration (toutes pages) : carte du HAUT calée ligne 4 (= haut de la
    # bande verticale, donc aucun gris au-dessus) ; gouttière d'1 ligne en haut (sous l'en-tête),
    # entre les blocs et en bas (dernier bloc jusqu'à la ligne 34, ligne 35 = respiration basse).
    "Eco2": [
        {"from": [3, 21], "to": [12, 34]},   # bloc 3 (bas)
        {"from": [3, 4], "to": [12, 19]},    # bloc 2 (haut) : row4 aligné bande, gouttière row20
    ],
    "Eco3": [
        {"from": [3, 23], "to": [12, 34]},   # bloc 5 (bas)
        {"from": [3, 4], "to": [12, 21]},    # bloc 4 (haut) : row4, gouttière row22
    ],
    "Arm1": [
        # cols 4-13 (col 14 = marge droite). Blocs 1 et 2 de largeur égale (≈51 vs 54 fr), côte à
        # côte, gouttière FINE créée par les marges (la col 10 ferait 18.7fr, trop large en paysage).
        {"from": [3, 20], "to": [12, 34]},                        # bloc 3 (bas) : cols 4-13
        {"from": [3, 4], "to": [8, 18], "marge": "margin-right:10px;"},   # bloc 1 : cols 4-9
        {"from": [9, 4], "to": [12, 18], "marge": "margin-left:10px;"},   # bloc 2 : cols 10-13
    ],
    "Lgt1": [
        # bloc 1 (adéquation) : carte PLEINE LARGEUR (cols 4-13, même largeur que le bloc 2) ;
        # contient titre, intro, tableau et commentaire à gauche + carte de sous-occupation à
        # l'intérieur, en haut à droite.
        {"from": [3, 4], "to": [12, 18]},    # bloc 1 : carte pleine largeur
        {"from": [3, 20], "to": [12, 34]},   # bloc 2 (tension Leboncoin) : bas, gouttière row20
    ],
    "Fon1": [
        # ordre du fichier : bloc 2 (bas-gauche), bloc 1 (haut), bloc 3 (bas-droite).
        # cols 4-13 (col 14 = marge droite). Blocs 2 et 3 côte à côte, gouttière FINE par marges.
        # Bloc 1 écourté d'1 ligne en bas (to row16) -> gouttière horizontale (row18) avant les
        # blocs 2/3 (qui démarrent row19) : respiration entre le haut et le bas de page.
        {"from": [3, 18], "to": [8, 34], "marge": "margin-right:10px;"},   # bloc 2 : cols 4-9
        {"from": [3, 4], "to": [12, 16]},                                 # bloc 1 : cols 4-13
        {"from": [9, 18], "to": [12, 34], "marge": "margin-left:10px;"},   # bloc 3 : cols 10-13
    ],
    "Env1": [
        # ordre du fichier : eau (bas pleine largeur), étiage (haut-gauche), GES (haut-droite).
        # Respiration (comme toutes les pages) : les 2 blocs du haut s'arrêtent row21 (-> bord bas
        # grid-row 23) et le bloc eau démarre row23 (-> grid-row 24) : 1 ligne de gouttière entre le
        # haut et le bas. Gouttière VERTICALE entre étiage (cols 4-9) et GES (cols 10-13) créée par
        # les marges 10px (col 9/10 trop larges pour une colonne vide). Respiration basse = row35.
        # NB : gouttière verticale créée par la SEULE marge droite de l'étiage. Pas de marge gauche
        # sur GES, sinon le fond se décale à droite alors que le badge/titre restent sur la grille
        # et sortent à gauche du bloc (le contenu du bloc GES est calé à gauche, comme l'étiage).
        {"from": [3, 23], "to": [12, 34]},                               # bloc 2 eau : cols 4-13, bas
        {"from": [3, 4], "to": [8, 21], "marge": "margin-right:16px;"},  # bloc 1 étiage : cols 4-9
        {"from": [9, 4], "to": [12, 21]},                                # bloc 3 GES : cols 10-13
    ],
    "Env2": [
        # ordre du fichier : exposition (bas-gauche), chaleur (haut-gauche), sécheresse (grande,
        # droite), croissance (bas-droite). Le relevé fait CHEVAUCHER les colonnes gauche/droite
        # sur la col 8 (source du bloc 4 débordait sur le bloc 5). Colonne gauche ÉLARGIE cols 4-8
        # (plus large) + marge droite 5mm = gouttière verticale égale à la respiration d'1 ligne
        # (15fr ≈ 4,95mm) entre blocs empilés ; colonne droite cols 9-14 (col 9 démarre au ras de
        # la gouttière). Le texte de gauche (cols 4-8) reçoit un retrait droit (padr) pour rester
        # DANS la carte malgré la marge (sinon le fond se rétrécit mais pas le texte). Respiration
        # d'1 ligne entre les blocs empilés + respiration basse (row36).
        {"from": [3, 18], "to": [7, 34], "marge": "margin-right:5mm;"},  # exposition : cols 4-8, bas
        {"from": [3, 4], "to": [7, 16], "marge": "margin-right:5mm;"},   # chaleur : cols 4-8, haut
        {"from": [8, 4], "to": [13, 22]},                                # sécheresse : cols 9-14, haut
        {"from": [8, 24], "to": [13, 34]},                               # croissance : cols 9-14, bas
    ],
    "Mob1": [
        # ordre du fichier : bloc 3 (bas pleine largeur), bloc 1 (grande carte flux, haut-gauche),
        # bloc 2 (déplacements/adulte, haut-droite). Alignement colonne de contenu (cols 4-13) ; le
        # bloc 1 démarrait col 3 (marge) dans le relevé, recalé col 4. Gouttière VERTICALE entre
        # bloc 1 (cols 4-10) et bloc 2 (cols 11-13) par marge droite 5mm. Gouttière d'1 ligne entre
        # le haut (blocs 1/2, jusqu'à row23) et le bas (bloc 3, dès row24). Respiration basse row36.
        {"from": [3, 24], "to": [12, 34]},                               # bloc 3 : cols 4-13, bas
        {"from": [3, 4], "to": [9, 22], "marge": "margin-right:5mm;"},   # bloc 1 flux : cols 4-10
        {"from": [10, 4], "to": [12, 22]},                               # bloc 2 : cols 11-13
    ],
}

# Ajustements géométriques de textboxes (page -> liste {txt: préfixe, from, to}) : rétrécit
# certains titres/paragraphes pour dégager une respiration (ex. avant le graphe de droite).
_TB_GEOM_AJUST = {
    "Eco2": [
        {"txt": "OCCUPATION DU FONCIER", "from": [4, 21], "to": [6, 24]},
        {"txt": "La part des emplois",   "from": [3, 25], "to": [6, 31]},
        {"txt": "Sources : OFER",        "from": [3, 32], "to": [6, 34]},
    ],
    "Arm1": [
        # titre 1 : s'étend sur le bloc 1 (cols 4-9), calage auto sur le badge 1
        {"txt": "QUELLE EST LA PART", "from": [4, 4], "to": [8, 7]},
        # bloc 2 (cols 10-13) : badge 2 et titre 2 repositionnés ensemble (fixe) ; le badge reçoit
        # un petit retrait gauche (pad) pour tenir dans la carte retraitée de 10px.
        {"txt": "2", "from": [9, 4], "to": [9, 6], "fixe": True, "pad": "padding-left:10px;"},
        {"txt": "EVOLUTION DU NOMBRE", "from": [9, 4], "to": [12, 6], "fixe": True},
    ],
    "Fon1": [
        # Titres 2 et 3 remontés d'1 ligne (row18) pour être calés en haut de leur carte blanche
        # (row19) comme le titre 1 l'est sur la sienne. Les badges 2/3 suivent (réalignés sur le titre).
        {"txt": "LA CONSOMMATION D'ENAF", "from": [4, 18], "to": [8, 23]},
        {"txt": "BILAN ZAN", "from": [9, 18], "to": [14, 23]},
        # badge 3 : carte bas-droite retraitée de 10px -> petit retrait gauche pour y tenir
        {"txt": "3", "from": [9, 18], "to": [9, 21], "pad": "padding-left:10px;"},
        # narratif bloc 1 : calé en HAUT sous le titre (comme la cible), pas centré verticalement.
        {"txt": "Le territoire a vu", "from": [3, 7], "to": [6, 16], "haut": True},
        # légende source (bas du bloc 1) : remontée d'1 ligne pour laisser une respiration sous
        # elle (carte écourtée à row16) et calée en haut de sa boîte.
        {"txt": "Les données COPERNICUS", "from": [7, 14], "to": [12, 15], "haut": True},
    ],
    "Env1": [
        # Narratifs contraints à la LARGEUR de leur bloc pour qu'ils ne débordent pas sur le bloc
        # voisin (ils s'enroulent alors sur plus de lignes, comme la cible). Calés en haut (haut).
        # étiage : narratif sous la carte, dans le bloc gauche (cols 4-8). Remonté d'1 ligne
        # (row17) pour tenir dans le bloc écourté (row21) avec la gouttière basse.
        {"txt": "L’évolution du débit", "from": [3, 17], "to": [7, 21], "haut": True},
        # eau : narratif à GAUCHE du bloc bas (cols 4-8), la carte BRGM occupe la droite (cols 10-13).
        {"txt": "Le BRGM a produit", "from": [3, 26], "to": [7, 34], "haut": True},
        # titre GES calé au bord droit de la zone de contenu (col 13, pas col 14 = marge).
        {"txt": "SOBRIETE DU TERRITOIRE", "from": [9, 4], "to": [12, 7]},
    ],
    "Env2": [
        # Colonne gauche ÉLARGIE (cols 4-8) : titres et narratifs sur toute la largeur du bloc, avec
        # un retrait DROIT (padr 7mm) pour rester dans la carte dont le fond est rétréci de 5mm. La
        # source « ...TRACC DREAL (2026) » s'enroule sur 2 lignes. Narratifs calés en HAUT (haut).
        {"txt": "CHALEUR DIURNE", "from": [3, 4], "to": [7, 6], "padr": "padding-right:7mm;"},
        {"txt": "Le nombre de jours", "from": [3, 15], "to": [7, 17], "haut": True, "padr": "padding-right:7mm;"},
        {"txt": "EXPOSITION DES POPULATIONS", "from": [3, 18], "to": [7, 23], "padr": "padding-right:7mm;"},
        {"txt": "Comme dans toute la région", "from": [3, 30], "to": [7, 34], "haut": True, "padr": "padding-right:7mm;"},
        # Colonne droite décalée en col 9 (col 8 absorbée dans la gouttière) : on déplace les
        # pastilles de droite (6 = sécheresse en haut, 7 = croissance en bas) d'une colonne vers la
        # droite ; leurs titres se recalent sur elles. NB : la numérotation suit la cible (lecture
        # colonne par colonne : 4 et 5 à gauche, 6 et 7 à droite), donc la pastille de droite en
        # haut est "6" et non "5".
        {"txt": "6", "from": [8, 3], "to": [8, 6]},
        {"txt": "7", "from": [8, 24], "to": [8, 26]},
    ],
    "Mob1": [
        # Titre + source du bloc 1 contraints à la largeur du bloc (cols 4-10) pour ne pas déborder
        # sur le bloc 2 ; retrait droit (padr) pour rester dans la carte (marge 5mm). Le relevé
        # place la pastille 2 en col 10 (hors du bloc 2 qui démarre col 11) : on la décale en col 11
        # (son titre se recale dessus et cesse de chevaucher le bloc 1). Titre bloc 2 borné cols 11-13.
        {"txt": "DESTINATION DES FLUX", "from": [4, 4], "to": [9, 6], "padr": "padding-right:7mm;"},
        {"txt": "2", "from": [10, 3], "to": [10, 6]},
        {"txt": "NOMBRE DE DEPLACEMENTS", "from": [10, 4], "to": [12, 7]},
    ],
}


def _blocs_fond(page):
    """Cartes blanches de fond (z-index 0), une par bloc du classeur. Une carte peut porter une
    "marge" CSS (ex. margin-left/right) pour créer une gouttière fine entre deux blocs côte à côte
    sans passer par une colonne de grille (trop large en paysage)."""
    cartes_page = _CARTES_FOND_AJUST.get(page, CARTES_FOND.get(page, []))
    return [{"classe": "carte-fond", "style": _box_grid(c) + c.get("marge", ""), "html": ""}
            for c in cartes_page]


def _page(page, ctx, mode):
    """Construit une page thématique : cartes de fond (dessous), cartes + données,
    puis la couche texte (dessus)."""
    blocs = _blocs_fond(page)                       # cartes blanches, derrière tout
    blocs += _blocs_cartes(page, ctx["niveau"], ctx["code"], mode)
    blocs += _contenu.get(page, lambda c: [])(ctx)
    blocs += _blocs_textboxes(page)                 # la couche texte passe au-dessus
    return _env.get_template("page_generique.html.j2").render(
        territoire=ctx["territoire"], bande=BANDES[page], blocs=blocs, logo=LOGO_URI)


# ---- Contenus spécifiques : graphiques et tableaux (le texte vient des textboxes) ----

def _stats_pop_2022(pop):
    """Phrase de synthèse des effectifs par âge en 2022 (reproduit la 2e ligne de Pop1)."""
    i = 4  # 2022
    def arrondi(v):
        return int(round(v / 100.0)) * 100
    pr = pop["parts"]
    return (f"En 2022, le territoire comptabilisait près de {_fmt(arrondi(pop['moins25'][i]))} "
            f"personnes de moins de 25 ans (soit {pr['moins25'][i]*100:.0f}% de la population), "
            f"{_fmt(arrondi(pop['a25_64'][i]))} personnes âgées de 25 à 64 ans "
            f"({pr['a25_64'][i]*100:.0f}% de la population), {_fmt(arrondi(pop['p65'][i]))} "
            f"personnes de plus de 65 ans ({pr['p65'][i]*100:.0f}% de la population).")


# Couleurs des courbes démographiques (Pop1) : total bleu nuit, 3 classes d'âge.
_COUL_DEMO = [("Pop. Totale", "total", "#15396B"),
              ("Moins de 25 ans", "moins25", "#E8732A"),
              ("25 à 64 ans", "a25_64", "#2E8B57"),
              ("65 ans et plus", "p65", "#1EBADF")]


def _edito(ctx, texte):
    """Reformulation éditoriale IA d'un constat factuel value-dépendant (chiffres conservés),
    avec repli sur la formule déterministe. Garde anti cold-start : dès qu'une génération
    constate le GPU endormi (repli), les blocs suivants retombent DIRECTEMENT sur la formule
    pour ne pas accumuler les attentes (sinon ~8 narratifs x budget d'attente)."""
    if not texte or ctx.get("_ia_froid"):
        return texte
    out, src = ia.reformuler(texte)
    if src == "repli":
        ctx["_ia_froid"] = True
    return out


def _c_pop1(ctx):
    pop = ctx["pop"]
    import html as _h
    # Classeur (drawing3) : à gauche commentaire (IA) + phrase de synthèse, puis la
    # courbe multi-séries 1990-2022 (Graphique 17) ; carte d'évolution à droite,
    # 3 cartes de projection en bas. Pas de courbe de projection dans le bloc 2.
    series = [(lib, pop[cle][:5], coul) for lib, cle, coul in _COUL_DEMO]
    # Deux blocs de texte calés en HAUT (align-items via .c-haut) pour éviter le grand vide
    # entre eux ; la courbe récupère la place ainsi dégagée et garde une marge basse pour
    # que sa légende respire (grid-row 13/22, pas jusqu'au bas de la carte).
    blocs = []
    # Signalement du repli IA : uniquement dans l'aperçu web (le PDF livrable reste propre).
    # 'repli' = IA configurée mais indisponible lors de CETTE génération (GPU endormi/erreur).
    if ctx.get("mode") == "web" and ctx.get("commentaire_ia_source") == "repli":
        blocs.append({"classe": "ia-repli", "style": "grid-column:4/10; grid-row:6/7;",
                      "html": "Commentaire : synthèse de repli (IA souveraine indisponible "
                              "lors de la génération). Régénérer IA réveillée pour le texte éditorial."})
    blocs += [
        # Commentaire IA : 4 lignes (7/11) au lieu de 3 ; la synthèse éditoriale souveraine
        # est un peu plus longue que l'ancien texte formule, cette hauteur évite le
        # chevauchement avec la phrase de synthèse (le prompt borne aussi la longueur).
        {"classe": "commentaire c-haut", "style": "grid-column:4/10; grid-row:7/11;",
         "html": _h.escape(ctx.get("commentaire_ia", ""))},
        {"classe": "commentaire c-haut", "style": "grid-column:4/10; grid-row:11/14;",
         "html": _h.escape(_stats_pop_2022(pop))},
        {"classe": "graphe", "style": "grid-column:4/10; grid-row:14/22;",
         "html": charts.courbes_multiples(pop["annees"][:5], series)},
    ]
    return blocs


def _c_pop2(ctx):
    import html as _h
    pop, pyr = ctx["pop"], ctx["pyramide"]
    idx = (0, 4, 5)  # 1990, 2022, 2050
    parts = [[pop["parts"]["moins25"][i] * 100, pop["parts"]["a25_64"][i] * 100, pop["parts"]["p65"][i] * 100]
             for i in idx]
    bruts = [[pop["moins25"][i], pop["a25_64"][i], pop["p65"][i]] for i in idx]
    totaux = [pop["total"][i] for i in idx]
    blocs = [
        # pyramide des âges (Graphique 4 du classeur : C6:H18).
        {"classe": "graphe", "style": "grid-column:4/8; grid-row:7/18;",
         "html": charts.pyramide(pyr["bandes"], pyr["hommes"], pyr["femmes"])},
        # barres de structure (graphe autonome) : années + totaux d'habitants + légende des
        # classes + flèches de variation intégrés au SVG (cf. charts.structure_age), à droite
        # de la pyramide. Les libellés correspondants de la couche texte sont supprimés
        # (_TB_SUPPRIMES) pour éviter doublon et chevauchement.
        {"classe": "graphe", "style": "grid-column:8/13; grid-row:9/18;",
         "html": charts.structure_age([1990, 2022, 2050], parts, bruts, totaux)},
    ]
    # Commentaire de synthèse (haut-droite, DANS la carte), reconstruit à partir des effectifs.
    gain = totaux[1] >= totaux[0]
    s65 = pop["p65"][4] >= pop["p65"][0]
    part65_hausse = pop["parts"]["p65"][5] >= pop["parts"]["p65"][4]
    txt = (f"Le territoire {'gagne' if gain else 'perd'} de la population depuis 1990. "
           f"Le nombre de personnes de plus de 65 ans a {'augmenté' if s65 else 'diminué'} "
           f"entre 1990 et 2022. Les projections prévoient que la part des personnes âgées de "
           f"plus de 65 ans {'augmentera' if part65_hausse else 'diminuera'} d'ici 2050.")
    blocs.append({"classe": "commentaire", "style": "grid-column:9/13; grid-row:5/8;",
                  "html": _h.escape(_edito(ctx, txt))})
    # Légende de la carte des pics de population : bloc unique (carré + période + description)
    # reproduisant la légende QGIS du classeur. Les 4 textes correspondants de la couche
    # textboxes sont supprimés (_TB_SUPPRIMES) pour éviter le doublon et le mauvais appariement.
    pics = [("#2A1F57", "1800 – 1940", "Pic de pop. dans les communes agricoles"),
            ("#3FA535", "1940 – 1980", "Pic de pop. dans les communes industrielles"),
            ("#C6D830", "1980 – 2015",
             "Pic de pop. dans les communes urbaines, frontalières et péri&#8209;urbaines")]
    groupes = "".join(
        f'<div class="lg-grp"><div class="lg-row"><span class="lg-sw" style="background:{c}">'
        f'</span><b>{per}</b></div><div class="lg-desc">{desc}</div></div>'
        for c, per, desc in pics)
    html = ('<div class="lg-tit">Période au cours de laquelle a eu lieu le pic '
            'de population communale</div>' + groupes)
    blocs.append({"classe": "legende legende-pics",
                  "style": "grid-column:11/14; grid-row:22/34;", "html": html})
    return blocs


def _c_eco1(ctx):
    """Schéma PRODUIRE/CAPTER/FIXER : image d'origine (sans chiffres) + valeurs du
    territoire posées aux emplacements du classeur (richesse territoriale, revenu/hab,
    revenus productifs G3/G4 et présentiels G1/G2)."""
    eco = ctx["economie"]
    ei = ctx["eco_infog"]
    lignes = dict(eco["lignes"])
    g3g4 = lignes.get("Revenus productifs (G3/G4)", 0)   # flux productif (101 millions €)
    g1g2 = lignes.get("Revenus présentiels (G1/G2)", 0)  # flux présentiel (271 millions €)
    NAVY, GOLD = "#15396B", "#C8921A"
    # Formats conformes à la cible : flux en « N millions € », richesse « N M€ »,
    # revenu/hab « N € » (sans espace fine de séparation des milliers).
    def _mln(v):
        return f"{int(round(v / 1e6))} millions €"
    def _me(v):
        return f"{int(round(v / 1e6))} M€"
    def _n(v):
        return str(int(round(v)))
    def _evol(r):
        return f"{round(r * 100)}% (2008-2021)" if r is not None else ""
    def _nz(v, html):
        return html if v else ""   # masque un slot si la donnée manque
    # Blocs emplois (sur PRODUIRE / FIXER) : 2 lignes comme la cible -> « N emplois (2021) »
    # sur une ligne, puis l'évolution dessous.
    evp, evg = ei.get("evol_productifs"), ei.get("evol_presentiels")
    emploi_p = (f"{_n(ei['emplois_productifs'])}<span class='uu'> emplois (2021)</span>"
                + (f"<span class='ev'>{_evol(evp)}</span>" if evp is not None else ""))
    emploi_g = (f"{_n(ei['emplois_presentiels'])}<span class='uu'> emplois (2021)</span>"
                + (f"<span class='ev'>{_evol(evg)}</span>" if evg is not None else ""))
    # (left%, top%, taille pt, couleur, html) EXPRIMÉS dans le repère de l'image recadrée
    # (909x628), relevés sur la cible (boîte de contenu x:295-1700, y:165-1140 de la page).
    # Les libellés fixes (« Richesse territoriale », « actifs... », « emplois ») sont déjà
    # dans l'image : on ne pose que les valeurs du territoire, au même endroit que la cible.
    vals = [
        (12.5, 34.1, 12, NAVY, _nz(ei['actifs_sortants'], _n(ei['actifs_sortants'] or 0))),   # 5727
        (12.5, 51.3, 12, NAVY, _nz(ei['actifs_entrants'], _n(ei['actifs_entrants'] or 0))),   # 7664
        (52.3, 46.5, 8.5, NAVY, _mln(ei['tourisme'])),   # 134 millions € (navy, au-dessus de la flèche)
        (65.3, 46.5, 8.5, NAVY, _mln(ei['capte'])),      # 534 millions € (navy, au-dessus de la flèche)
        (46.0, 51.0, 8, "#ffffff", _mln(g3g4)),          # 101 millions € (BLANC, dans la flèche navy)
        (46.0, 55.8, 8, "#ffffff", _mln(g1g2)),          # 271 millions € (BLANC, dans la flèche navy)
        (57.0, 53.5, 13, NAVY, _me(eco['total'])),       # 1041 M€
        # bloc revenu/hab : texte complet aligné à gauche, comme la cible
        (79.0, 57.5, 6.3, NAVY,
         f"={_n(eco['revenu_hab'])}&nbsp;€ de richesses présentes<br>ramenées au nombre d'habitants",
         "txt"),
        (35.5, 73.2, 8, "#ffffff", emploi_p),            # 4361 emplois en haut de la boîte PRODUIRE (blanc)
        (58.5, 73.2, 8, "#ffffff", emploi_g),            # 18849 emplois en haut de la boîte FIXER (blanc)
    ]
    spans = ""
    for item in vals:
        x, y, sz, col, html = item[:5]
        if not html:
            continue
        cls = f" {item[5]}" if len(item) > 5 and item[5] else ""
        spans += (f'<span class="val{cls}" style="left:{x}%; top:{y}%; '
                  f'font-size:{sz}pt; color:{col}">{html}</span>')
    inner = (f'<div class="infog-wrap"><img src="{INFOG_ECO1_URI}" alt="Circulation des richesses">'
             f'{spans}</div>')
    return [{"classe": "infog", "style": "grid-column:3/15; grid-row:4/36;", "html": inner}]


# Palette du classeur (empilage bas->haut) : centre-ville rose, économiques jaune, autres bleu.
_COUL_FONCIER = [("Surfaces centre-ville", "centre_ville", "#C0398B"),
                 ("Surfaces économiques", "economiques", "#F2C230"),
                 ("Autres surfaces", "autres", "#2E6CB5")]


def _ticks(vmin, vmax, pas):
    import math
    d = math.floor(vmin / pas) * pas
    out = []
    while d <= vmax:
        out.append(d)
        d += pas
    return out


def _c_fon1(ctx):
    import html as _h
    fs = ctx["foncier_series"]
    men = ctx["menages_ha"]
    zan = ctx["zan"]
    series = [(lib, fs[cle], coul) for lib, cle, coul in _COUL_FONCIER]
    blocs = [
        # Bloc 1 : surfaces bâties empilées (Graphique 21 : zone droite G4:M18).
        {"classe": "graphe", "style": "grid-column:7/14; grid-row:7/15;",
         "html": charts.aires_empilees(fs["annees"], series,
                                       titre="Évolution des surfaces bâties (en hectares)")},
        # Bloc 2 : ménages accueillis par hectare, classement régional (Graphique 5).
        # cols 4-7 : dans la carte (cols 4-9), sans déborder à gauche (col 3 = marge) ni chevaucher
        # le commentaire (cols 8-9).
        {"classe": "graphe", "style": "grid-column:4/8; grid-row:25/35;",
         "html": charts.distribution(
             men["valeurs"], men["cible"], cible_valeur=None,  # pas de callout rouge (style de rang)
             nom_cible=ctx["territoire"]["nom"] if men["cible"] is not None else None,
             couleur="#F2C230", decimales=1,
             grille=_ticks(min(men["valeurs"]), max(men["valeurs"]), 30))},
        # Bloc 3 : bilan ZAN, consommation annuelle d'ENAF (Graphique 31).
        {"classe": "graphe", "style": "grid-column:10/14; grid-row:24/33;",
         "html": charts.zan_bilan(zan["annees"], zan["conso"], zan["annee_scission"],
                                  zan["tendance"], zan["annees_proj"])},
    ]
    # Commentaires rédigés (dynamiques), comme dans le classeur.
    if men["cible_valeur"] is not None:
        moy = sum(men["valeurs"]) / len(men["valeurs"])
        sup = men["cible_valeur"] >= moy
        men_txt = (
            f"Entre 2009 et 2021, le territoire a accueilli {men['cible_valeur']:.0f} "
            f"ménages par hectare d'ENAF consommé pour le logement. Ce chiffre est "
            f"{'supérieur' if sup else 'inférieur'} à la moyenne régionale "
            f"({moy:.0f} ménages accueillis par hectare) et traduit une consommation "
            f"d'ENAF plutôt {'efficace' if sup else 'peu efficace'}.")
        blocs.append({"classe": "commentaire", "style": "grid-column:8/10; grid-row:25/35; padding-right:12px;",
                      "html": _h.escape(_edito(ctx, men_txt))})
    obs = [v for y, v in zip(zan["annees"], zan["conso"]) if y <= 2020]
    rec = [v for y, v in zip(zan["annees"], zan["conso"]) if y >= zan["annee_scission"]]
    if obs and rec:
        r0 = sum(obs) / len(obs)
        r1 = sum(rec) / len(rec)
        tend = "une stagnation" if abs(r1 - r0) < 0.15 * r0 else ("une hausse" if r1 > r0 else "une baisse")
        zan_txt = (
            f"La consommation d'ENAF entre 2021 et 2023 semble indiquer {tend} de la "
            f"consommation de foncier par rapport à la décennie précédente.")
        blocs.append({"classe": "commentaire", "style": "grid-column:10/14; grid-row:33/36; padding-left:12px; padding-right:4px;",
                      "html": _h.escape(_edito(ctx, zan_txt))})
    return blocs


# Couleurs des catégories d'armature (majeur -> local), + gris pour hors armature.
_COUL_ARM = {4: "#0D2D52", 3: "#C63391", 2: "#FF914D", 1: "#FFD91D"}


def _c_arm1(ctx):
    arm = ctx["armature"]
    pa = ctx["part_armature"]
    import html as _h
    poles = arm["total_communes"] - arm["hors_armature"]
    part = (pa["cible_valeur"] * 100) if pa["cible_valeur"] is not None else (
        poles / arm["total_communes"] * 100 if arm["total_communes"] else 0)
    moy = pa["moyenne"] * 100
    sens = "au-dessus" if part >= moy else "en-dessous"
    t20, t80 = arm["total_2020"], arm["total_1980"]
    dev, perd = arm["devenues"], arm["perdues_categorie"]
    blocs = [
        # Bloc 1 : part des communes dans l'armature, rang régional des 113 EPCI (comme Eco2),
        # territoire en surbrillance orange.
        {"classe": "graphe", "style": "grid-column:4/10; grid-row:9/16;",
         "html": charts.distribution(
             [v * 100 for v in pa["valeurs"]], pa["cible"], None,
             nom_cible=ctx["territoire"]["nom"] if pa["cible"] is not None else None,
             couleur="#156082", couleur_cible="#E97132", unite="%", decimales=0,
             grille=[0, 20, 40, 60, 80, 100], suffixe_grille="%",
             titre="Part des communes dans l'armature des 113 EPCI")},
        # Bloc 2 (droite, cols 10-13, carte retraitée 10px) : tableau d'évolution des centralités
        # (macro ColorierToutesCategories), sous le commentaire (cible : titre, texte, infographie).
        {"classe": "graphe", "style": "grid-column:10/14; grid-row:11/19; padding-left:10px;",
         "html": charts.tableau_centralites(arm["categories"])},
    ]
    part_txt = (
        f"{part:.0f}% des communes du territoire constituent un pôle de l'armature, "
        f"ce qui le situe {sens} de la moyenne régionale ({moy:.0f}%).")
    blocs.append({"classe": "commentaire", "style": "grid-column:4/10; grid-row:16/19; padding-right:10px;",
                  "html": _h.escape(_edito(ctx, part_txt))})
    txt2 = (f"Sur le périmètre du territoire, on compte {t20} centres en 2020 alors qu'on en "
            f"comptait {t80} en 1980.")
    if perd:
        txt2 += f" {perd} centre{'s' if perd > 1 else ''} a perdu une catégorie de centralité."
    if dev:
        txt2 += f" {dev} commune{'s' if dev > 1 else ''} {'sont' if dev > 1 else 'est'} devenue{'s' if dev > 1 else ''} des centralités."
    blocs.append({"classe": "commentaire", "style": "grid-column:10/14; grid-row:8/11; font-size:8pt; padding-left:12px; padding-right:12px;",
                  "html": _h.escape(_edito(ctx, txt2))})
    # Bloc 3 : poids démographique/économique de l'armature (données armature.xlsx) + phrase
    # narrative conditionnelle (diffusion/concentration). La 2e phrase est éditoriale (variait
    # avec Gemini dans le classeur) : suivi dans TITRES_EDITORIAUX_IA.md pour le passage IA.
    pds = ctx["armature_poids"]
    eh, ee = pds["evol_hab"], pds["evol_emp"]
    _pt = lambda v: f"{abs(v) * 100:.1f}".replace(".", ",")
    verbe = "diminué" if eh < 0 else "augmenté"
    pl_h = "s" if abs(eh) * 100 >= 2 else ""
    if abs(ee) < 0.01:
        emp_txt = "celle des emplois est plutôt stable"
    else:
        emp_txt = (f"celle des emplois a {'progressé' if ee > 0 else 'reculé'} de "
                   f"{_pt(ee)} point{'s' if abs(ee) * 100 >= 2 else ''}")
    p1 = (f"Les {poles} communes de l'armature accueillent {pds['part_hab'] * 100:.0f}% des "
          f"habitants et {pds['part_emp'] * 100:.0f}% des emplois du territoire. La proportion "
          f"d'habitants a {verbe} de {_pt(eh)} point{pl_h} entre 2009 et 2021 tandis que "
          f"{emp_txt}.")
    if eh < 0:
        p2 = ("Les habitants ont donc tendance à se diffuser sur l'ensemble du territoire tandis "
              "que les emplois restent plutôt dans les polarités, ce qui peut avoir des "
              "conséquences sur l'organisation du territoire notamment en termes de mobilité.")
    else:
        p2 = ("L'armature tend à concentrer habitants et emplois, ce qui structure l'organisation "
              "du territoire et les enjeux de mobilité.")
    # texte centré (verticalement par .commentaire, horizontalement) entre les 2 cartes (cols 9-10)
    blocs.append({"classe": "commentaire", "style": "grid-column:9/11; grid-row:23/35; text-align:center;",
                  "html": _h.escape(_edito(ctx, p1)) + "<br><br>" + _h.escape(p2)})
    return blocs


def _c_lgt1(ctx):
    import html as _h
    occ = ctx["logement"]
    p = occ["parc"]
    # Texte d'intro (données parc, reproduit Extractions!H175 du classeur) : calé en haut sous le
    # titre, à gauche (la carte de sous-occupation occupe la droite).
    intro = (f"Le territoire comptabilise {_fmt(p['total'])} logements ({_fmt(p['maisons'])} "
             f"maisons et {_fmt(p['appartements'])} appartements). {_fmt(p['rp'])} des logements "
             f"sont des résidences principales. {_fmt(p['rs'])} sont des résidences secondaires "
             f"et {_fmt(p['vac'])} sont déclarés vacants.")
    # Commentaire « faible taux d'occupation » (reproduit Extractions!J169) : part sous-occupée +
    # repère régional fixe (33%).
    faible = (f"{round(occ['faible_occupation']*100)}% des logements du territoire ont un faible "
              f"taux d'occupation. A l'échelle de la région, ce taux est de 33%.")
    return [
        {"classe": "commentaire c-haut", "style": "grid-column:4/10; grid-row:7/10; padding-left:11px;",
         "html": _h.escape(intro)},
        # Tableau d'adéquation, SOUS l'intro « Le tableau ci-dessus présente... » (textbox ligne 10).
        # Démarré à la ligne 12 (gouttière ligne 11) pour que ses en-têtes ne chevauchent pas ce texte.
        {"classe": "graphe", "style": "grid-column:4/10; grid-row:12/18;",
         "html": charts.matrice_occupation(occ["tailles"], occ["personnes"], occ["matrice"])},
        {"classe": "commentaire c-haut", "style": "grid-column:4/9; grid-row:18/20; padding-left:11px;",
         "html": _h.escape(faible)},
    ]


# --- Légendes de cartes reconstruites (vocabulaires fixes, couleurs des styles QGIS) ---
def _legende(titre, items, sous_titre=None):
    import html as _h
    tt = f'<div class="lg-tit">{_h.escape(titre)}'
    if sous_titre:
        tt += f'<small>{_h.escape(sous_titre)}</small>'
    tt += "</div>"
    rows = "".join(
        f'<div class="lg-row"><span class="lg-sw" style="background:{c}"></span>'
        f'<span>{_h.escape(lab)}</span></div>' for c, lab in items)
    return f'<div class="legende">{tt}{rows}</div>'


# Indice de vulnérabilité en eau (couleurs relevées du style QGIS « Eau »).
_LEG_EAU = [("#e8718d", "Inférieur à 2 (le plus vulnérable)"),
            ("#ddb24c", "Compris entre 2 et 3"), ("#bded58", "Compris entre 3 et 4"),
            ("#5ae7e5", "Compris entre 4 et 5"), ("#89a2e6", "Compris entre 5 et 7"),
            ("#ab4cff", "Supérieur à 7 (le moins vulnérable)")]
# Émissions de GES/hab (rampe mauve échantillonnée sur la carte, quantiles régionaux).
_LEG_GES = [("#5e3a6e", "22,7 à 82,0"), ("#7a4f8c", "19,0 à 22,6"), ("#9a6fa8", "11,0 à 18,9"),
            ("#b48fbe", "8,9 à 10,9"), ("#c9add2", "6,3 à 8,7"), ("#dac6e0", "3,8 à 6,2"),
            ("#e8d9ec", "3,3 à 3,7"), ("#f3ebf5", "2,8 à 3,2")]
# Évolution du débit d'étiage estival (jaune/orange/rouge + territoires en déséquilibre).
_LEG_ETIAGE = [("#f4d44e", "0 à -10 %"), ("#e8912f", "-10 % à -20 %"),
               ("#ce3b2a", "< -20 %"), ("#b7a9c4", "Territoires en déséquilibre quantitatif")]
# Nombre de flux (rampe bleue ; borne haute dépendante du territoire -> « et plus »).
_LEG_FLUX = [("#eaf0f6", "0 à 10"), ("#c6d8ea", "10 à 100"), ("#8bb3d6", "100 à 1 000"),
             ("#3d74b0", "1 000 à 2 000"), ("#10316a", "2 000 et plus")]


def _c_env1(ctx):
    import html as _h
    # Légendes reconstruites pour les cartes étiage et GES (nos images sont recadrées sans
    # légende). La carte « Eau » (BRGM) porte déjà SA légende cuite dans l'image : pas de
    # légende ajoutée ici (sinon doublon, cf. cible qui n'en montre qu'une).
    blocs = [
        {"classe": "legende", "style": "grid-column:8/10; grid-row:14/19;",
         "html": _legende("Débit d'étiage en 2050", _LEG_ETIAGE)},
        {"classe": "legende", "style": "grid-column:12/14; grid-row:8/19;",
         "html": _legende("Émissions de GES", _LEG_GES, "par habitant (tCO2e)")},
    ]
    # Texte éditorial value-dépendant du bloc GES (sous la carte) : valeur du territoire +
    # position vs moyenne régionale (reproduit la phrase de la cible).
    g = ctx["ges"]
    if g.get("valeur") is not None:
        v = f"{g['valeur']:.1f}".replace(".", ",")
        pos = "au-dessus" if g["valeur"] >= g["moyenne"] else "au-dessous"
        txt = (f"Les émissions de GES par habitants du territoire sont estimées à {v} tCO2e, "
               f"ce qui le situe {pos} de la moyenne régionale.")
        blocs.append({"classe": "commentaire c-haut",
                      # grid-row 19 (pas 18) : 1 ligne de respiration entre la carte et le texte.
                      "style": "grid-column:10/14; grid-row:19/23; padding-left:11px;",
                      "html": _h.escape(_edito(ctx, txt))})
    return blocs


def _c_mob1(ctx):
    """Mob1 : légende des flux (bloc 1) + 2 narratifs value-dépendants reproduits des formules du
    classeur (feuille Extractions) : bloc 2 = H206 (déplacements/adulte + distance moyenne vs
    région), bloc 3 = I216 (part du revenu consacrée au carburant vs moyenne régionale)."""
    def _fr(v, dec):
        return f"{v:.{dec}f}".replace(".", ",")

    blocs = [
        {"classe": "legende", "style": "grid-column:8/10; grid-row:19/24;",
         "html": _legende("Nombre de flux", _LEG_FLUX)},
    ]
    # Bloc 2 (NOMBRE DE DEPLACEMENTS PAR ADULTE) : sous la carte dpladult.
    m = ctx["mob_depl"]
    if m.get("depl_adulte") is not None and m.get("distance") is not None and m.get("distance_region"):
        dist, reg = m["distance"], m["distance_region"]
        cmp = "inférieure à" if dist < 0.9 * reg else ("proche de" if dist < 1.1 * reg else "supérieure à")
        txt = (f"Les habitants adultes du territoire réalisent environ {_fr(m['depl_adulte'], 1)} "
               f"déplacements par jour, quel que soit le motif. Ces déplacements ont une distance "
               f"moyenne de {_fr(dist, 0)} km. Cette distance moyenne est {cmp} celle réalisée par "
               f"les habitants en région ({_fr(reg, 1)} km).")
        blocs.append({"classe": "tb", "style": "grid-column:11/14; grid-row:17/24; "
                      "justify-content:flex-start; font-size:8pt; color:#111; text-align:left; "
                      "padding-left:11px; padding-right:11px;", "html": _rendu_texte(_edito(ctx, txt))})
    # Bloc 3 (PART DES COUTS DE CARBURANT) : sous le titre, à gauche de la carte partcarb.
    e = ctx["mob_essence"]
    if e.get("part") is not None and e.get("part_region"):
        p, reg = e["part"], e["part_region"]
        cmp = "inférieur" if p < 0.9 * reg else ("similaire" if p < 1.1 * reg else "supérieur")
        txt = (f"{_fr(p * 100, 1)}% des revenus des actifs du territoire sont consacrés aux "
               f"déplacements. Ce chiffre est {cmp} à la moyenne régionale "
               f"(environ {_fr(reg * 100, 1)}%).")
        blocs.append({"classe": "tb", "style": "grid-column:4/10; grid-row:30/35; "
                      "justify-content:flex-start; font-size:8pt; color:#111; text-align:left; "
                      "padding-left:11px;", "html": _rendu_texte(_edito(ctx, txt))})
    return blocs


def _c_eco2(ctx):
    des = ctx["desequilibre"]
    return [
        # Part des emplois productifs, classement régional des EPCI (Graphique 9,
        # bas-droite). L'EPCI courant est en surbrillance ; la part est en %.
        {"classe": "graphe", "style": "grid-column:9/14; grid-row:23/35;",
         "html": charts.distribution(
             [v * 100 for v in des["valeurs"]], des["cible"],
             None,  # pas de callout chiffré : la valeur se lit sur l'axe % (comme le classeur)
             nom_cible=ctx["territoire"]["nom"] if des["cible"] is not None else None,
             couleur="#F6C6AD", couleur_cible="#E97132", unite="%", decimales=0,
             grille=[0, 20, 40, 60, 80, 100], suffixe_grille="%")},
    ]


def _c_eco3(ctx):
    """Eco3 bloc 4 : texte éditorial value-dépendant de la richesse retenue (rich_ret).
    Reproduit la phrase du classeur, avec la valeur du territoire et la moyenne régionale.
    (Bloc 5 : données REETER GMS 1981/2021 non fournies dans le package -> non rendu.)"""
    r = ctx["richesse_ret"]
    val = r.get("valeur")
    if val is None:
        return []
    moy = r["moyenne"]
    _eur = lambda v: f"{v:.1f}".replace(".", ",")
    cmp = "supérieure" if val >= moy else "inférieure"
    txt = (f"La richesse retenue par la consommation dans les grandes et moyennes surfaces "
           f"alimentaires du territoire est en moyenne de {_eur(val)} euros pour 100 € de "
           f"richesse présente. Cette valeur est {cmp} à la moyenne régionale ({_eur(moy)} €).")
    return [{"classe": "tb",
             "style": "grid-column:10/14; grid-row:10/16; font-size:8.5pt; color:#111; "
                      "text-align:left; padding-left:11px;",
             "html": _rendu_texte(_edito(ctx, txt))}]


_contenu = {"Pop1": _c_pop1, "Pop2": _c_pop2, "Eco1": _c_eco1, "Eco2": _c_eco2,
            "Eco3": _c_eco3, "Fon1": _c_fon1, "Arm1": _c_arm1, "Lgt1": _c_lgt1,
            "Env1": _c_env1, "Mob1": _c_mob1}


def construire(niveau: str, code: str, mode: str = "web") -> str:
    if niveau not in config.NIVEAUX:
        raise ValueError(f"Niveau inconnu : {niveau}")
    code = str(code)
    territoire = {"niveau": niveau, "code": code, "nom": referentiel.nom(niveau, code)}
    ctx = {
        "territoire": territoire, "code": code, "niveau": niveau,
        "pop": indicateurs.population(niveau, code),
        "pyramide": indicateurs.pyramide(niveau, code),
        "economie": indicateurs.economie(niveau, code),
        "eco_infog": indicateurs.economie_infographie(niveau, code),
        "foncier": indicateurs.foncier_surfaces(niveau, code),
        "foncier_series": indicateurs.foncier_series(niveau, code),
        "menages_ha": indicateurs.menages_par_ha(niveau, code),
        "zan": indicateurs.zan_consommation(niveau, code),
        "desequilibre": indicateurs.desequilibre_actifs(niveau, code),
        "richesse_ret": indicateurs.richesse_retenue(niveau, code),
        "ges": indicateurs.ges_emissions(niveau, code),
        "mob_depl": indicateurs.mobilite_deplacements(niveau, code),
        "mob_essence": indicateurs.mobilite_part_essence(niveau, code),
        "armature": indicateurs.armature(niveau, code),
        "part_armature": indicateurs.part_armature(niveau, code),
        "armature_poids": indicateurs.armature_poids(niveau, code),
        "logement": indicateurs.occupation_logement(niveau, code),
        "date": date.today().strftime("%d/%m/%Y"),
        "mode": mode,
    }
    ctx["commentaire_ia"], ctx["commentaire_ia_source"] = ia.commentaire_demographique(
        ctx["pop"], ctx["pyramide"])
    # Le commentaire démographique sert aussi de SONDE de réveil GPU : s'il est en repli
    # (GPU endormi au-delà du budget), on marque la génération « IA froide » pour que les
    # reformulations éditoriales des autres blocs retombent d'emblée sur leurs formules
    # (pas d'attente répétée). S'il a réussi ('ia'), le GPU est chaud -> reformulations rapides.
    ctx["_ia_froid"] = ctx["commentaire_ia_source"] == "repli"
    pages = [_env.get_template("page_garde.html.j2").render(
        territoire=territoire, date=ctx["date"],
        logo_region=LOGO_REGION_URI, logo_ici=LOGO_URI)]
    for page in ORDRE[1:]:
        pages.append(_page(page, ctx, mode))

    css = (_GAB / "portrait.css").read_text(encoding="utf-8")
    return _env.get_template("document.html.j2").render(territoire=territoire, css=css, pages=pages)
