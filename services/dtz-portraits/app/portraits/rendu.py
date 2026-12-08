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

from . import config, indicateurs, cartes, charts, referentiel, ia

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
    out = []
    for ln in lignes:
        esc = _h.escape(ln)
        if ln.strip().upper().startswith("SOURCE"):
            out.append(f'<span class="tb-src">{esc}</span>')
        else:
            out.append(esc)
    return "<br>".join(out)


# Textes de la couche textboxes qu'un contenu de page redessine lui-même.
_TB_SUPPRIMES = {
    "Pop2": {
        "Période au cours de laquelle a eu lieu le pic de population communale",
        "Communes généralement agricoles",
        "Communes généralement industrielles",
        "Communes généralement urbaines, frontalières ou périurbaines",
    },
}


def _blocs_textboxes(page):
    blocs = []
    for b in LAYOUT.get(page, []):
        txt = b["text"]
        sz = b.get("sz") or 8
        # Textes redessinés par la couche données (ex. légende des pics de population Pop2,
        # rendue comme un bloc unique carré+période+description pour un appariement correct).
        if txt.strip() in _TB_SUPPRIMES.get(page, ()):
            continue
        # Pastille numérotée : un chiffre, grande taille -> cercle bleu (comme le classeur)
        if txt.strip().isdigit() and sz >= 18:
            blocs.append({"classe": "tb tb-badge", "style": _box_grid(b),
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
        # un titre de rubrique (cyan) : retrait à gauche pour dégager la pastille numérotée
        # qui démarre dans la même colonne, et calage en haut de sa cellule (évite que le
        # titre « BILAN ZAN » recouvre les étiquettes d'axe posées juste en dessous).
        est_titre = b.get("color") == "1EBADF"
        pad = "padding-left:30px;" if est_titre else ""
        classe = "tb tb-titre" if est_titre else "tb"
        style = (_box_grid(b) +
                 f"font-size:{sz}pt; color:{col}; font-weight:{poids}; text-align:{al};{pad}")
        blocs.append({"classe": classe, "style": style, "html": _rendu_texte(txt)})
    return blocs


def _carte_src(couche, code, ext, mode):
    return cartes.web_url(couche, code, ext) if mode == "web" else cartes.url(couche, code, ext)


def _blocs_cartes(page, code, mode):
    blocs = []
    for couche, ext, zone in cartes.CATALOGUE.get(page, []):
        src = _carte_src(couche, code, ext, mode)
        inner = (f'<img src="{src}" alt="{couche}">' if src
                 else '<span class="manquante">Donnée cartographique non disponible pour ce territoire</span>')
        blocs.append({"classe": "carte", "style": _zone_grid(zone), "html": inner})
    return blocs


def _blocs_fond(page):
    """Cartes blanches de fond (z-index 0), une par bloc du classeur."""
    return [{"classe": "carte-fond", "style": _box_grid(c), "html": ""}
            for c in CARTES_FOND.get(page, [])]


def _page(page, ctx, mode):
    """Construit une page thématique : cartes de fond (dessous), cartes + données,
    puis la couche texte (dessus)."""
    blocs = _blocs_fond(page)                       # cartes blanches, derrière tout
    blocs += _blocs_cartes(page, ctx["code"], mode)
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


def _c_pop1(ctx):
    pop = ctx["pop"]
    import html as _h
    # Classeur (drawing3) : à gauche commentaire (IA) + phrase de synthèse, puis la
    # courbe multi-séries 1990-2022 (Graphique 17) ; carte d'évolution à droite,
    # 3 cartes de projection en bas. Pas de courbe de projection dans le bloc 2.
    series = [(lib, pop[cle][:5], coul) for lib, cle, coul in _COUL_DEMO]
    return [
        {"classe": "commentaire", "style": "grid-column:4/10; grid-row:7/11;",
         "html": _h.escape(ctx.get("commentaire_ia", ""))},
        {"classe": "commentaire", "style": "grid-column:4/10; grid-row:11/14;",
         "html": _h.escape(_stats_pop_2022(pop))},
        {"classe": "graphe", "style": "grid-column:4/10; grid-row:14/23;",
         "html": charts.courbes_multiples(pop["annees"][:5], series)},
    ]


def _c_pop2(ctx):
    import html as _h
    pop, pyr = ctx["pop"], ctx["pyramide"]
    idx = (0, 4, 5)  # 1990, 2022, 2050
    parts = [[pop["parts"]["moins25"][i] * 100, pop["parts"]["a25_64"][i] * 100, pop["parts"]["p65"][i] * 100]
             for i in idx]
    bruts = [[pop["moins25"][i], pop["a25_64"][i], pop["p65"][i]] for i in idx]
    totaux = [pop["total"][i] for i in idx]
    blocs = [
        # pyramide des âges (Graphique 4 du classeur : C6:H18) ; largeur réduite à la
        # colonne 8 pour laisser les étiquettes « En 1990/2022/2050 » (col. 8-9).
        {"classe": "graphe", "style": "grid-column:4/8; grid-row:7/19;",
         "html": charts.pyramide(pyr["bandes"], pyr["hommes"], pyr["femmes"])},
        # barres de structure AVEC valeurs du territoire (les années « En 1990/2022/2050 »
        # sont posées par la couche textboxes, d'où annees_labels=False).
        {"classe": "graphe", "style": "grid-column:9/12; grid-row:9/18;",
         "html": charts.structure_age([1990, 2022, 2050], parts, bruts,
                                      labels=True, annees_labels=False)},
    ]
    # Totaux d'habitants sous chaque étiquette « En 1990 / 2022 / 2050 » (col. 7-9).
    for k, r in enumerate((11, 14, 17)):
        blocs.append({"classe": "commentaire", "style": f"grid-column:7/9; grid-row:{r}/{r+2};",
                      "html": f"<b>{_fmt(totaux[k])}</b>&nbsp;habitants"})
    # Commentaire de synthèse (haut-droite), reconstruit à partir des effectifs.
    gain = totaux[1] >= totaux[0]
    s65 = pop["p65"][4] >= pop["p65"][0]
    part65_hausse = pop["parts"]["p65"][5] >= pop["parts"]["p65"][4]
    txt = (f"Le territoire {'gagne' if gain else 'perd'} de la population depuis 1990. "
           f"Le nombre de personnes de plus de 65 ans a {'augmenté' if s65 else 'diminué'} "
           f"entre 1990 et 2022. Les projections prévoient que la part des personnes âgées de "
           f"plus de 65 ans {'augmentera' if part65_hausse else 'diminuera'} d'ici 2050.")
    blocs.append({"classe": "commentaire", "style": "grid-column:9/14; grid-row:4/7;",
                  "html": _h.escape(txt)})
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
    g3g4 = lignes.get("Revenus productifs (G3/G4)", 0)
    g1g2 = lignes.get("Revenus présentiels (G1/G2)", 0)
    NAVY, GOLD = "#15396B", "#C8921A"
    def _nz(v, html):
        return html if v else ""   # masque un slot si la donnée manque
    # (left%, top%, taille pt, couleur, html) relevés sur l'image 1024x768 du classeur
    # (les libellés « Richesse territoriale (2021) », « actifs... », « emplois » sont déjà
    # dans l'image : on ne pose que les valeurs du territoire). Les flux captés (134/534)
    # se placent SOUS la boîte CAPTER, au niveau des flèches ; les revenus productifs (navy)
    # et présentiels (gold) juste à gauche de la boîte « Richesse territoriale ».
    vals = [
        (61.0, 60.0, 11, NAVY, f"{_eur(eco['total'])}"),
        (82.0, 55.0, 7.5, NAVY, f"{_fmt(eco['revenu_hab'])} €<span class='u'>par habitant</span>"),
        (55.5, 54.0, 8, NAVY, f"{_eur(g3g4)}"),
        (54.5, 58.0, 8, GOLD, f"{_eur(g1g2)}"),
        (55.5, 50.5, 8, NAVY, f"{_eur(ei['tourisme'])}"),
        (67.5, 50.5, 8, NAVY, f"{_eur(ei['capte'])}"),
        (20.5, 39.5, 9.5, NAVY, _nz(ei['actifs_sortants'], f"{_fmt(ei['actifs_sortants'] or 0)}")),
        (20.5, 51.5, 9.5, NAVY, _nz(ei['actifs_entrants'], f"{_fmt(ei['actifs_entrants'] or 0)}")),
        (43.0, 70.0, 7.5, NAVY, f"{_fmt(ei['emplois_productifs'])}<span class='u'>emplois (2021)</span>"),
        (56.5, 70.0, 7.5, NAVY, f"{_fmt(ei['emplois_presentiels'])}<span class='u'>emplois (2021)</span>"),
    ]
    spans = "".join(
        f'<span class="val" style="left:{x}%; top:{y}%; font-size:{sz}pt; color:{col}">{html}</span>'
        for x, y, sz, col, html in vals if html)
    inner = (f'<div class="infog-wrap"><img src="{INFOG_ECO1_URI}" alt="Circulation des richesses">'
             f'{spans}</div>')
    return [{"classe": "infog", "style": "grid-column:3/14; grid-row:5/34;", "html": inner}]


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
        {"classe": "graphe", "style": "grid-column:7/14; grid-row:7/16;",
         "html": charts.aires_empilees(fs["annees"], series,
                                       titre="Évolution des surfaces bâties (en hectares)")},
        # Bloc 2 : ménages accueillis par hectare, classement régional (Graphique 5).
        {"classe": "graphe", "style": "grid-column:3/8; grid-row:25/35;",
         "html": charts.distribution(
             men["valeurs"], men["cible"], men["cible_valeur"],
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
        blocs.append({"classe": "commentaire", "style": "grid-column:8/10; grid-row:25/35;",
                      "html": _h.escape(
                          f"Entre 2009 et 2021, le territoire a accueilli {men['cible_valeur']:.0f} "
                          f"ménages par hectare d'ENAF consommé pour le logement. Ce chiffre est "
                          f"{'supérieur' if sup else 'inférieur'} à la moyenne régionale "
                          f"({moy:.0f} ménages accueillis par hectare) et traduit une consommation "
                          f"d'ENAF plutôt {'efficace' if sup else 'peu efficace'}.")})
    obs = [v for y, v in zip(zan["annees"], zan["conso"]) if y <= 2020]
    rec = [v for y, v in zip(zan["annees"], zan["conso"]) if y >= zan["annee_scission"]]
    if obs and rec:
        r0 = sum(obs) / len(obs)
        r1 = sum(rec) / len(rec)
        tend = "une stagnation" if abs(r1 - r0) < 0.15 * r0 else ("une hausse" if r1 > r0 else "une baisse")
        blocs.append({"classe": "commentaire", "style": "grid-column:10/14; grid-row:33/36;",
                      "html": _h.escape(
                          f"La consommation d'ENAF entre 2021 et 2023 semble indiquer {tend} de la "
                          f"consommation de foncier par rapport à la décennie précédente.")})
    return blocs


# Couleurs des catégories d'armature (majeur -> local), + gris pour hors armature.
_COUL_ARM = {4: "#0D2D52", 3: "#C63391", 2: "#FF914D", 1: "#FFD91D"}


def _c_arm1(ctx):
    arm = ctx["armature"]
    # Waffle : une case par commune, groupée par catégorie puis hors armature (gris).
    groupes = [(c["libelle"], c["n2020"], _COUL_ARM[c["code"]]) for c in arm["categories"]]
    groupes.append(("hors armature", arm["hors_armature"], "#C9CDD2"))
    # Histogramme évolution 1980 -> 2020 par catégorie.
    cats = [c["libelle"].replace("centre ", "").capitalize() for c in arm["categories"]]
    series = [("1980", [c["n1980"] for c in arm["categories"]], "#9aa0a6"),
              ("2020", [c["n2020"] for c in arm["categories"]], config.COULEURS["bleu_nuit"])]
    import html as _h
    poles = arm["total_communes"] - arm["hors_armature"]
    part = (poles / arm["total_communes"] * 100) if arm["total_communes"] else 0
    n2020 = sum(c["n2020"] for c in arm["categories"])
    n1980 = sum(c["n1980"] for c in arm["categories"])
    blocs = [
        {"classe": "graphe", "style": "grid-column:4/9; grid-row:8/16;",
         "html": charts.waffle(groupes)},
        {"classe": "graphe", "style": "grid-column:9/14; grid-row:8/16;",
         "html": charts.barres_groupees(cats, series)},
    ]
    # Commentaires reconstruits à partir des effectifs de l'armature.
    blocs.append({"classe": "commentaire", "style": "grid-column:4/9; grid-row:16/19;",
                  "html": _h.escape(
                      f"{part:.0f}% des communes du territoire constituent un pôle de "
                      f"l'armature ({poles} communes sur {arm['total_communes']}).")})
    evol = "autant de" if n2020 == n1980 else (f"{n2020} centres en 2020 contre {n1980}")
    blocs.append({"classe": "commentaire", "style": "grid-column:9/14; grid-row:16/19;",
                  "html": _h.escape(
                      f"Sur le périmètre du territoire, on compte {evol} en 1980, "
                      f"traduisant l'évolution de la hiérarchie des centralités.")})
    blocs.append({"classe": "commentaire", "style": "grid-column:8/11; grid-row:25/33;",
                  "html": _h.escape(
                      f"Les {poles} communes de l'armature concentrent l'essentiel des habitants "
                      f"et des emplois du territoire, ce qui pose des enjeux d'organisation et de "
                      f"mobilité à l'échelle du territoire.")})
    return blocs


def _c_lgt1(ctx):
    occ = ctx["logement"]
    # Tableau d'adéquation posé SOUS l'intro « Le tableau ci-dessus présente... »
    # (textbox ligne 10) pour éviter le chevauchement relevé sur les PDF.
    return [
        {"classe": "graphe", "style": "grid-column:3/11; grid-row:12/21;",
         "html": charts.matrice_occupation(occ["tailles"], occ["personnes"], occ["matrice"])},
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
    return [
        {"classe": "legende", "style": "grid-column:8/10; grid-row:14/19;",
         "html": _legende("Débit d'étiage en 2050", _LEG_ETIAGE)},
        {"classe": "legende", "style": "grid-column:12/14; grid-row:8/19;",
         "html": _legende("Émissions de GES", _LEG_GES, "par habitant (tCO2e)")},
        {"classe": "legende", "style": "grid-column:13/14; grid-row:28/36;",
         "html": _legende("Vulnérabilité en eau", _LEG_EAU)},
    ]


def _c_mob1(ctx):
    return [
        {"classe": "legende", "style": "grid-column:8/10; grid-row:19/24;",
         "html": _legende("Nombre de flux", _LEG_FLUX)},
    ]


def _c_eco2(ctx):
    des = ctx["desequilibre"]
    return [
        # Part des emplois productifs, classement régional des EPCI (Graphique 9,
        # bas-droite). L'EPCI courant est en surbrillance ; la part est en %.
        {"classe": "graphe", "style": "grid-column:9/14; grid-row:23/35;",
         "html": charts.distribution(
             [v * 100 for v in des["valeurs"]], des["cible"],
             (des["cible_valeur"] * 100) if des["cible_valeur"] is not None else None,
             nom_cible=ctx["territoire"]["nom"] if des["cible"] is not None else None,
             couleur="#E8956B", unite="%", decimales=0,
             grille=[0, 20, 40, 60, 80, 100], suffixe_grille="%")},
    ]


_contenu = {"Pop1": _c_pop1, "Pop2": _c_pop2, "Eco1": _c_eco1, "Eco2": _c_eco2,
            "Fon1": _c_fon1, "Arm1": _c_arm1, "Lgt1": _c_lgt1,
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
        "armature": indicateurs.armature(niveau, code),
        "logement": indicateurs.occupation_logement(niveau, code),
        "date": date.today().strftime("%d/%m/%Y"),
    }
    ctx["commentaire_ia"] = ia.commentaire_demographique(ctx["pop"], ctx["pyramide"])
    pages = [_env.get_template("page_garde.html.j2").render(
        territoire=territoire, date=ctx["date"],
        logo_region=LOGO_REGION_URI, logo_ici=LOGO_URI)]
    for page in ORDRE[1:]:
        pages.append(_page(page, ctx, mode))

    css = (_GAB / "portrait.css").read_text(encoding="utf-8")
    return _env.get_template("document.html.j2").render(territoire=territoire, css=css, pages=pages)
