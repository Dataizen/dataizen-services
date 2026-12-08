"""Graphiques en SVG (vectoriels, nets à l'impression).

On reconstruit les graphiques natifs d'Excel en SVG pour en garder la maîtrise
(couleurs, étiquettes de valeurs), plutôt que de coller des images figées.
"""
import math

from . import config

BLEU = config.COULEURS["bleu_nuit"]


def _fmt(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", " ")


def courbe(annees, valeurs, largeur=460, hauteur=210, couleur=BLEU, titre=None):
    """Courbe d'évolution avec marqueurs et étiquettes de valeurs (style Pop1)."""
    mgauche, mdroite, mhaut, mbas = 10, 14, 24 if titre else 14, 28
    w = largeur - mgauche - mdroite
    h = hauteur - mhaut - mbas
    vmax = max(valeurs) * 1.08
    vmin = min(min(valeurs) * 0.92, 0)
    n = len(annees)

    def x(i):
        return mgauche + (w * i / (n - 1) if n > 1 else w / 2)

    def y(v):
        return mhaut + h - h * (v - vmin) / (vmax - vmin or 1)

    pts = [(x(i), y(valeurs[i])) for i in range(n)]
    poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)

    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial, sans-serif" width="100%" height="100%">']
    if titre:
        s.append(f'<text x="{largeur/2:.0f}" y="14" text-anchor="middle" '
                 f'font-size="11" font-weight="bold" fill="{BLEU}">{titre}</text>')
    # ligne de base
    s.append(f'<line x1="{mgauche}" y1="{mhaut+h:.0f}" x2="{mgauche+w:.0f}" y2="{mhaut+h:.0f}" '
             f'stroke="#bbb" stroke-width="1"/>')
    # courbe
    s.append(f'<polyline points="{poly}" fill="none" stroke="{couleur}" stroke-width="2.5"/>')
    for i, (px, py) in enumerate(pts):
        s.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{couleur}"/>')
        s.append(f'<text x="{px:.1f}" y="{py-7:.1f}" text-anchor="middle" font-size="9" '
                 f'font-weight="bold" fill="{couleur}">{_fmt(valeurs[i])}</text>')
        s.append(f'<text x="{px:.1f}" y="{mhaut+h+14:.0f}" text-anchor="middle" font-size="9" '
                 f'fill="#444">{annees[i]}</text>')
    s.append("</svg>")
    return "".join(s)


def courbes_multiples(annees, series, largeur=460, hauteur=220):
    """Plusieurs courbes sur un même repère avec légende (évolution démographique Pop1).

    series : liste de (nom, valeurs, couleur). Axe Y à partir de 0, grille légère.
    """
    mg, md, mh, mb = 34, 10, 10, 34
    w = largeur - mg - md
    h = hauteur - mh - mb
    n = len(annees)
    vmax = max((max(v) for _n, v, _c in series), default=1) * 1.08 or 1
    # paliers "ronds" pour la grille
    pas = 10000 if vmax > 20000 else (5000 if vmax > 8000 else 2000)
    xf = lambda i: mg + (w * i / (n - 1) if n > 1 else w / 2)
    yf = lambda v: mh + h - h * v / vmax
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    g = 0
    while g <= vmax:
        s.append(f'<line x1="{mg}" y1="{yf(g):.1f}" x2="{mg+w:.0f}" y2="{yf(g):.1f}" stroke="#e6e6e6" stroke-width="0.6"/>')
        s.append(f'<text x="{mg-3}" y="{yf(g)+2:.1f}" text-anchor="end" font-size="6.5" fill="#888">{_fmt(g)}</text>')
        g += pas
    for nom, vals, coul in series:
        poly = " ".join(f"{xf(i):.1f},{yf(vals[i]):.1f}" for i in range(n))
        s.append(f'<polyline points="{poly}" fill="none" stroke="{coul}" stroke-width="2"/>')
    for i, an in enumerate(annees):
        s.append(f'<text x="{xf(i):.1f}" y="{mh+h+12:.0f}" text-anchor="middle" font-size="7.5" fill="#555">{an}</text>')
    # légende
    lx = mg
    for nom, _v, coul in series:
        s.append(f'<line x1="{lx:.0f}" y1="{hauteur-7:.0f}" x2="{lx+14:.0f}" y2="{hauteur-7:.0f}" stroke="{coul}" stroke-width="2.4"/>')
        s.append(f'<text x="{lx+17:.0f}" y="{hauteur-4:.0f}" font-size="7" fill="#444">{nom}</text>')
        lx += 24 + len(nom) * 4.4
    s.append("</svg>")
    return "".join(s)


def pyramide(bandes, hommes, femmes, largeur=360, hauteur=300,
             coul_homme="#1F6E8C", coul_femme="#E8732A"):
    """Pyramide des âges : Hommes à droite (bleu), Femmes à gauche (orange) — Pop2.
    Axe horizontal des effectifs au bas (graduations symétriques femmes/hommes)."""
    mhaut, mbas = 18, 30
    maxe = max(max(hommes or [1]), max(femmes or [1])) or 1
    n = len(bandes)
    h = (hauteur - mhaut - mbas)
    bh = h / n
    cx = largeur / 2
    demi = largeur / 2 - 30
    ybas = mhaut + n * bh
    # pas « rond » pour les graduations de l'axe
    brut = maxe / 3.0
    mag = 10 ** math.floor(math.log10(brut)) if brut > 0 else 1
    pas = next((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= brut), 10 * mag)
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    s.append(f'<text x="{cx*0.5:.0f}" y="12" text-anchor="middle" font-size="9" fill="{coul_femme}">Femmes</text>')
    s.append(f'<text x="{cx*1.5:.0f}" y="12" text-anchor="middle" font-size="9" fill="{coul_homme}">Hommes</text>')
    for i in range(n):
        y = mhaut + i * bh
        lw = demi * femmes[i] / maxe
        rw = demi * hommes[i] / maxe
        s.append(f'<rect x="{cx-lw:.1f}" y="{y:.1f}" width="{lw:.1f}" height="{bh-1:.1f}" fill="{coul_femme}"/>')
        s.append(f'<rect x="{cx:.1f}" y="{y:.1f}" width="{rw:.1f}" height="{bh-1:.1f}" fill="{coul_homme}"/>')
        if i % 2 == 0:
            s.append(f'<text x="{cx:.1f}" y="{y+bh*0.75:.1f}" text-anchor="middle" font-size="6" fill="#333">{bandes[i]}</text>')
    # axe horizontal + graduations symétriques
    s.append(f'<line x1="{cx-demi:.1f}" y1="{ybas:.1f}" x2="{cx+demi:.1f}" y2="{ybas:.1f}" '
             f'stroke="#9aa0a6" stroke-width="0.8"/>')
    v = 0.0
    while v <= maxe + 1e-6:
        dx = demi * v / maxe
        for sgn in ((1,) if v == 0 else (-1, 1)):
            x = cx + sgn * dx
            s.append(f'<line x1="{x:.1f}" y1="{ybas:.1f}" x2="{x:.1f}" y2="{ybas+3:.1f}" '
                     f'stroke="#9aa0a6" stroke-width="0.8"/>')
            s.append(f'<text x="{x:.1f}" y="{ybas+11:.1f}" text-anchor="middle" font-size="6" '
                     f'fill="#777">{_fmt(int(round(v)))}</text>')
        v += pas
    s.append("</svg>")
    return "".join(s)


def structure_age(annees, parts, bruts, totaux, largeur=500, hauteur=250):
    """Barres de structure par classe d'âge (Pop2), graphe autonome reproduisant la cible :
    à gauche l'année + le total d'habitants ; au centre les 3 barres empilées (part par classe,
    valeur brute dans le segment) ; entre les barres des flèches de variation (% par classe et
    % total à gauche). 1re année (1990) en gris de référence.

    parts/bruts : triplets [moins25, 25-64, 65+] par année ; totaux : total d'habitants/année.
    """
    cls = ["#2E6CB5", "#15396B", "#CC2127"]        # moins25 bleu, 25-64 bleu nuit, 65+ rouge
    noms = ["Moins de 25 ans", "25 à 64 ans", "65 ans et plus"]
    coul_hab = ["#8a8f96", "#CC2127", "#2E6CB5"]   # habitants : 1990 gris, 2022 rouge, 2050 bleu
    mgauche, mhaut = 104, 26
    bh, gap = 28, 44
    full = largeur - mgauche - 14

    def pct(a, b):
        if not a:
            return ""
        v = (b - a) / a * 100.0
        return f"{'+' if v >= 0 else '−'}{abs(round(v))}%"

    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">',
         '<defs><marker id="arr" markerWidth="7" markerHeight="7" refX="5.5" refY="3" '
         'orient="auto"><path d="M0,0 L6,3 L0,6 z" fill="#5a5a5a"/></marker></defs>']

    # Légende des classes en haut (petit carré gris + libellé), répartie sur la largeur des barres.
    lx = mgauche
    for k in range(3):
        w = full / 3.0
        cxk = lx + w / 2.0
        s.append(f'<rect x="{cxk-32:.0f}" y="6" width="7" height="7" fill="#b7bcc2"/>')
        s.append(f'<text x="{cxk-22:.0f}" y="12.5" font-size="8.5" fill="#444">{noms[k]}</text>')
        lx += w

    ys, centers = [], []
    for i in range(len(annees)):
        y = mhaut + i * (bh + gap)
        ys.append(y)
        # année + total d'habitants, à gauche
        s.append(f'<text x="2" y="{y+bh*0.44:.0f}" font-size="10.5" font-weight="bold" '
                 f'fill="#0D2D52">En {annees[i]}</text>')
        s.append(f'<text x="2" y="{y+bh*0.44+13:.0f}" font-size="9.5" '
                 f'fill="{coul_hab[i]}">{_fmt(totaux[i])} habitants</text>')
        # barre empilée
        x = mgauche
        cc = []
        for k in range(3):
            w = full * parts[i][k] / 100.0
            colr = "#9aa0a6" if i == 0 else cls[k]
            # léger retrait à droite -> séparateur blanc entre segments (visible aussi sur la
            # barre grise de 1990, comme la cible).
            wv = max(w - 2.5, 1.0) if k < 2 else w
            s.append(f'<rect x="{x:.1f}" y="{y:.0f}" width="{wv:.1f}" height="{bh}" fill="{colr}"/>')
            if w > 26:
                s.append(f'<text x="{x+w/2:.1f}" y="{y+bh*0.64:.0f}" text-anchor="middle" '
                         f'font-size="8.5" fill="#fff" font-weight="bold">{_fmt(bruts[i][k])}</text>')
            cc.append(x + w / 2.0)
            x += w
        centers.append(cc)

    # Flèches de variation entre barres consécutives : % par classe + % total à gauche.
    for i in range(len(annees) - 1):
        y0b = ys[i] + bh
        y1 = ys[i + 1]
        # total à gauche (flèche verticale courte + libellé)
        xmid = 20
        s.append(f'<line x1="{xmid}" y1="{y0b+6:.0f}" x2="{xmid}" y2="{y1-4:.0f}" '
                 f'stroke="#5a5a5a" stroke-width="1.1" marker-end="url(#arr)"/>')
        s.append(f'<text x="{xmid+6}" y="{(y0b+y1)/2+3:.0f}" font-size="9.5" '
                 f'font-weight="bold" fill="#333">{pct(totaux[i], totaux[i+1])}</text>')
        # par classe : flèche diagonale centre haut -> centre bas
        for k in range(3):
            cu, cl = centers[i][k], centers[i + 1][k]
            s.append(f'<line x1="{cu:.1f}" y1="{y0b+3:.0f}" x2="{cl:.1f}" y2="{y1-3:.0f}" '
                     f'stroke="#5a5a5a" stroke-width="1" marker-end="url(#arr)"/>')
            s.append(f'<text x="{(cu+cl)/2+5:.1f}" y="{(y0b+y1)/2+3:.0f}" font-size="8.5" '
                     f'fill="#333">{pct(bruts[i][k], bruts[i+1][k])}</text>')
    s.append("</svg>")
    return "".join(s)


def waffle(groupes, largeur=360, hauteur=170, cols=13):
    """Gaufre (waffle) : une case par commune, colorée par catégorie d'armature.

    groupes : liste de (libelle, effectif, couleur), dans l'ordre d'affichage.
    Les communes hors armature (gris) viennent en dernier. Grille de `cols` colonnes.
    """
    total = sum(g[1] for g in groupes) or 1
    cell = (largeur - 8) / cols
    gap = cell * 0.14
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    i = 0
    for _lib, n, coul in groupes:
        for _ in range(int(n)):
            r, c = divmod(i, cols)
            x = 4 + c * cell
            y = 4 + r * cell
            s.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell-gap:.1f}" '
                     f'height="{cell-gap:.1f}" rx="1.5" fill="{coul}"/>')
            i += 1
    s.append("</svg>")
    return "".join(s)


def barres_groupees(categories, series, largeur=440, hauteur=200):
    """Histogramme à barres groupées. categories : libellés d'axe X.
    series : liste de (nom, valeurs, couleur). Étiquettes de valeur au-dessus."""
    mg, md, mh, mb = 24, 8, 14, 34
    w = largeur - mg - md
    h = hauteur - mh - mb
    vmax = max((max(v) for _n, v, _c in series), default=1) * 1.15 or 1
    ncat = len(categories)
    gc = w / ncat
    ns = len(series)
    bw = gc * 0.72 / ns
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    s.append(f'<line x1="{mg}" y1="{mh+h:.0f}" x2="{mg+w:.0f}" y2="{mh+h:.0f}" stroke="#bbb"/>')
    for ci in range(ncat):
        base = mg + ci * gc + gc * 0.14
        for si, (_n, vals, coul) in enumerate(series):
            v = vals[ci]
            bh = h * v / vmax
            x = base + si * bw
            y = mh + h - bh
            s.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw-2:.1f}" height="{bh:.1f}" fill="{coul}"/>')
            s.append(f'<text x="{x+bw/2-1:.1f}" y="{y-2:.1f}" text-anchor="middle" '
                     f'font-size="7" fill="#333" font-weight="bold">{int(round(v))}</text>')
        s.append(f'<text x="{mg+ci*gc+gc/2:.1f}" y="{mh+h+11:.0f}" text-anchor="middle" '
                 f'font-size="7" fill="#444">{categories[ci]}</text>')
    # légende
    lx = mg
    for si, (nom, _v, coul) in enumerate(series):
        s.append(f'<rect x="{lx:.0f}" y="{hauteur-12:.0f}" width="8" height="8" fill="{coul}"/>')
        s.append(f'<text x="{lx+11:.0f}" y="{hauteur-5:.0f}" font-size="7" fill="#444">{nom}</text>')
        lx += 30 + len(nom) * 4
    s.append("</svg>")
    return "".join(s)


def matrice_occupation(tailles, personnes, matrice, largeur=460, hauteur=220):
    """Tableau d'adéquation logement/ménage (Lgt1).

    Lignes = taille du logement (T1..T5), colonnes = nombre de personnes (1..5).
    Fond « feu tricolore » selon l'écart taille logement / taille ménage
    (diagonale = adéquation, vert) ; chaque case affiche l'effectif et sa part ;
    colonne et ligne de totaux comme dans le classeur.
    """
    nc, nr = len(personnes), len(tailles)
    total = sum(sum(r) for r in matrice) or 1
    # feu tricolore par écart |i-j| (couleurs exactes des remplissages du classeur Lgt1) :
    # 0 vert, 1 vert clair, 2 jaune, 3 ambre, 4 rouge.
    feu = ["#8ED973", "#DAF2D0", "#FCF97F", "#FFC000", "#F74F21"]
    mg, mh = 26, 16          # marge gauche (libellés T) et haute (en-têtes de colonnes)
    tot_w, tot_h = 56, 20    # colonne et ligne « Total » (large : contient effectif + part)
    cw = (largeur - mg - tot_w) / nc
    ch = (hauteur - mh - tot_h) / nr
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    for j, p in enumerate(personnes):
        lib = f"{p} pers." if j < nc - 1 else f"{p} pers. et +"
        s.append(f'<text x="{mg+j*cw+cw/2:.1f}" y="{mh-5:.0f}" text-anchor="middle" '
                 f'font-size="8" font-weight="bold" fill="#333">{lib}</text>')
    s.append(f'<text x="{mg+nc*cw+tot_w/2:.1f}" y="{mh-5:.0f}" text-anchor="middle" '
             f'font-size="8" font-weight="bold" fill="{BLEU}">Total</text>')
    col_tot = [0] * nc
    for i, t in enumerate(tailles):
        y = mh + i * ch
        lib_t = t if i < nr - 1 else f"{t} et +"
        s.append(f'<text x="{mg-4:.0f}" y="{y+ch/2+3:.1f}" text-anchor="end" '
                 f'font-size="8" font-weight="bold" fill="#333">{lib_t}</text>')
        row_tot = 0
        for j in range(nc):
            v = matrice[i][j]
            row_tot += v
            col_tot[j] += v
            x = mg + j * cw
            fill = feu[min(abs(i - j), len(feu) - 1)]
            s.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw-1.3:.1f}" height="{ch-1.3:.1f}" '
                     f'fill="{fill}"/>')
            pct = 100 * v / total
            s.append(f'<text x="{x+cw/2:.1f}" y="{y+ch/2+2.5:.1f}" text-anchor="middle" '
                     f'font-size="7" fill="#222">{_fmt(v)} <tspan fill="#777">({pct:.0f}%)</tspan></text>')
        # total de ligne (effectif + part, comme la cible)
        xt = mg + nc * cw
        s.append(f'<text x="{xt+tot_w/2:.1f}" y="{y+ch/2+2.5:.1f}" text-anchor="middle" '
                 f'font-size="7" font-weight="bold" fill="{BLEU}">{_fmt(row_tot)} '
                 f'<tspan font-weight="normal" fill="#777">({100*row_tot/total:.0f}%)</tspan></text>')
    # Cadre noir épais autour des 2 dernières lignes (T4 et T5+) : emphase « sous-occupation »
    # (grands logements), comme la cible.
    for i in (nr - 2, nr - 1):
        s.append(f'<rect x="{mg:.1f}" y="{mh+i*ch:.1f}" width="{nc*cw-1.3:.1f}" '
                 f'height="{ch-1.3:.1f}" fill="none" stroke="#111" stroke-width="1.4"/>')
    # ligne de totaux (colonnes)
    yt = mh + nr * ch
    s.append(f'<text x="{mg-4:.0f}" y="{yt+tot_h/2+3:.1f}" text-anchor="end" '
             f'font-size="8" font-weight="bold" fill="{BLEU}">Total</text>')
    for j in range(nc):
        s.append(f'<text x="{mg+j*cw+cw/2:.1f}" y="{yt+tot_h/2+3:.1f}" text-anchor="middle" '
                 f'font-size="7" font-weight="bold" fill="{BLEU}">{_fmt(col_tot[j])} '
                 f'<tspan font-weight="normal" fill="#777">({100*col_tot[j]/total:.0f}%)</tspan></text>')
    # pas de total général (case bas-droite laissée vide, comme la cible)
    s.append("</svg>")
    return "".join(s)


def aires(annees, valeurs, largeur=440, hauteur=200, couleur=BLEU, titre=None):
    """Graphique en aires (reproduit l'aire 'surfaces bâties' de Fon1)."""
    mg, md, mh, mb = 38, 10, 22 if titre else 10, 26
    w = largeur - mg - md
    h = hauteur - mh - mb
    vmax = max(valeurs) * 1.1 or 1
    n = len(annees)
    xf = lambda i: mg + (w * i / (n - 1) if n > 1 else w / 2)
    yf = lambda v: mh + h - h * v / vmax
    pts = [(xf(i), yf(valeurs[i])) for i in range(n)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" font-family="Arial" width="100%" height="100%">']
    if titre:
        s.append(f'<text x="{largeur/2:.0f}" y="13" text-anchor="middle" font-size="10" font-weight="bold" fill="{BLEU}">{titre}</text>')
    s.append(f'<polygon points="{mg},{mh+h:.0f} {poly} {mg+w:.0f},{mh+h:.0f}" fill="{couleur}" fill-opacity="0.25"/>')
    s.append(f'<polyline points="{poly}" fill="none" stroke="{couleur}" stroke-width="2"/>')
    for i, (x, y) in enumerate(pts):
        if i % 2 == 0 or i == n - 1:
            s.append(f'<text x="{x:.1f}" y="{mh+h+12:.0f}" text-anchor="middle" font-size="7" fill="#555">{annees[i]}</text>')
    s.append(f'<text x="{mg-4}" y="{yf(vmax)+8:.0f}" text-anchor="end" font-size="7" fill="#777">{_fmt(vmax)}</text>')
    s.append("</svg>")
    return "".join(s)


def aires_empilees(annees, series, largeur=520, hauteur=250, titre=None):
    """Aires empilées (reproduit « Évolution des surfaces bâties » de Fon1).

    series : liste de (nom, valeurs, couleur), empilées de bas en haut. Affiche la
    valeur de départ (gauche) et d'arrivée (droite) de chaque bande, et une légende
    à droite avec l'évolution en % sur la période.
    """
    mg, md, mh, mb = 42, 150, 20 if titre else 12, 28
    w = largeur - mg - md
    h = hauteur - mh - mb
    n = len(annees)
    totaux = [sum(series[j][1][i] for j in range(len(series))) for i in range(n)]
    vmax = (max(totaux) * 1.06) or 1
    xf = lambda i: mg + (w * i / (n - 1) if n > 1 else w / 2)
    yf = lambda v: mh + h - h * v / vmax
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    if titre:
        s.append(f'<text x="{(mg+w)/2:.0f}" y="13" text-anchor="middle" font-size="9.5" '
                 f'font-style="italic" font-weight="bold" fill="#333">{titre}</text>')
    bas = [0.0] * n
    haut_pile = len(series) - 1  # index de la bande du sommet (« autres surfaces »)
    milieux = []  # (couleur, y_gauche, y_droite, label_g, label_d) pour les étiquettes
    pct_leg = []  # évolution % par bande (ordre bas->haut)
    for j, (nom, vals, coul) in enumerate(series):
        haut = [bas[i] + vals[i] for i in range(n)]
        pts_h = " ".join(f"{xf(i):.1f},{yf(haut[i]):.1f}" for i in range(n))
        pts_b = " ".join(f"{xf(i):.1f},{yf(bas[i]):.1f}" for i in range(n - 1, -1, -1))
        s.append(f'<polygon points="{pts_h} {pts_b}" fill="{coul}" stroke="#fff" stroke-width="0.5"/>')
        yg = (yf(haut[0]) + yf(bas[0])) / 2
        yd = (yf(haut[-1]) + yf(bas[-1])) / 2
        # La bande du sommet est étiquetée avec le TOTAL empilé (comme la cible :
        # 584 -> 1076 ha, +84 %) ; les autres bandes avec leur composante propre.
        if j == haut_pile:
            lab0, lab1 = totaux[0], totaux[-1]
        else:
            lab0, lab1 = vals[0], vals[-1]
        milieux.append((coul, yg, yd, lab0, lab1))
        pct_leg.append((lab1 / lab0 - 1) * 100 if lab0 else 0)
        bas = haut
    # étiquettes début (gauche) et fin (droite) par bande
    for coul, yg, yd, v0, v1 in milieux:
        s.append(f'<text x="{mg-4:.0f}" y="{yg+2:.1f}" text-anchor="end" font-size="8" '
                 f'font-weight="bold" fill="{coul}">{_fmt(v0)} ha</text>')
        s.append(f'<text x="{mg+w+4:.0f}" y="{yd+2:.1f}" text-anchor="start" font-size="8" '
                 f'font-weight="bold" fill="{coul}">{_fmt(v1)} ha</text>')
    # axe des années (tous les millésimes, comme la cible : 1975, 1980 ... 2020)
    for i, an in enumerate(annees):
        s.append(f'<text x="{xf(i):.1f}" y="{mh+h+12:.0f}" text-anchor="middle" '
                 f'font-size="7" fill="#555">{an}</text>')
    # légende à droite : carré + nom + évolution % sur une MÊME ligne (comme la cible).
    ly = mh + 6
    for idx, (nom, vals, coul) in enumerate(reversed(series)):  # du haut (autres) vers le bas
        pct = pct_leg[len(series) - 1 - idx]
        s.append(f'<rect x="{mg+w+10:.0f}" y="{ly:.0f}" width="9" height="9" fill="{coul}"/>')
        s.append(f'<text x="{mg+w+22:.0f}" y="{ly+8:.0f}" font-size="7.5" fill="#333">{nom}</text>')
        s.append(f'<text x="{mg+w+md-6:.0f}" y="{ly+8:.0f}" text-anchor="end" font-size="8.5" '
                 f'font-weight="bold" fill="{BLEU}">+{pct:.0f}%</text>')
        ly += 20
    s.append("</svg>")
    return "".join(s)


def distribution(valeurs, cible=None, cible_valeur=None, nom_cible=None,
                 largeur=440, hauteur=170, couleur="#F2C230", couleur_cible="#CC2127",
                 unite="", decimales=1, grille=None, suffixe_grille="", titre=None):
    """Distribution régionale : une barre fine par EPCI, triée croissante, avec
    l'EPCI courant en surbrillance (histogrammes de rang Eco2 / Fon1).

    valeurs : liste déjà triée. cible : index de la barre à mettre en évidence.
    nom_cible : si fourni, trait pleine hauteur + nom pivoté sur la cible.
    grille : liste de valeurs Y pour les lignes de repère (+ étiquettes).
    titre : si fourni, titre en gras centré au-dessus du graphe.
    """
    mg, md, mh, mb = 30, 10, (22 if titre else 10), 8
    w = largeur - mg - md
    h = hauteur - mh - mb
    vmax = max(valeurs) if valeurs else 1
    vmin = min(min(valeurs), 0) if valeurs else 0
    span = (vmax - vmin) or 1
    n = len(valeurs) or 1
    bw = w / n
    yf = lambda v: mh + h - h * (v - vmin) / span
    y0 = yf(0)
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    if titre:
        s.append(f'<text x="{largeur/2:.0f}" y="11" text-anchor="middle" font-size="9" '
                 f'font-weight="bold" fill="#1a1a1a">{titre}</text>')
    # grille horizontale + étiquettes d'axe
    for gv in (grille or []):
        s.append(f'<line x1="{mg}" y1="{yf(gv):.1f}" x2="{mg+w:.0f}" y2="{yf(gv):.1f}" '
                 f'stroke="#e6e6e6" stroke-width="0.6"/>')
        s.append(f'<text x="{mg-3}" y="{yf(gv)+2:.1f}" text-anchor="end" font-size="7" '
                 f'fill="#999">{gv:.0f}{suffixe_grille}</text>')
    for i, v in enumerate(valeurs):
        x = mg + i * bw
        top = yf(v)
        yy, hh = min(top, y0), abs(top - y0)
        col = couleur_cible if i == cible else couleur
        s.append(f'<rect x="{x:.2f}" y="{yy:.2f}" width="{max(bw-0.35,0.6):.2f}" '
                 f'height="{max(hh,0.4):.2f}" fill="{col}"/>')
    s.append(f'<line x1="{mg}" y1="{y0:.1f}" x2="{mg+w:.0f}" y2="{y0:.1f}" stroke="#bbb" stroke-width="0.6"/>')
    if cible is not None:
        xc = mg + cible * bw + bw / 2
        if nom_cible:  # trait vertical gris clair (comme la cible) + nom pivoté bas->haut
            s.append(f'<line x1="{xc:.1f}" y1="{mh:.0f}" x2="{xc:.1f}" y2="{mh+h:.0f}" '
                     f'stroke="#D9D9D9" stroke-width="1"/>')
            _ly = min(mh + len(nom_cible) * 4.1, mh + h - 2)
            s.append(f'<text x="{xc-3:.1f}" y="{_ly:.1f}" font-size="7" fill="#555" '
                     f'transform="rotate(-90 {xc-3:.1f} {_ly:.1f})" text-anchor="start">{nom_cible}</text>')
        if cible_valeur is not None:
            yv = yf(cible_valeur)
            ly = (yv - 4) if cible_valeur >= 0 else (yv + 10)
            s.append(f'<text x="{xc:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="8.5" '
                     f'font-weight="bold" fill="{couleur_cible}">{cible_valeur:.{decimales}f}{unite}</text>')
    s.append("</svg>")
    return "".join(s)


_CENTRA_COUL = {4: "#FFD91D", 3: "#FF914D", 2: "#C63391", 1: "#0D2D52"}
_CENTRA_LIB = {4: "Centres majeurs", 3: "Centres structurants",
               2: "Centres intermédiaires", 1: "Centres locaux"}


def tableau_centralites(cats, taille=13):
    """Tableau d'évolution des centralités (Arm1 bloc 2), reproduit la macro Excel
    ColorierToutesCategories : par catégorie, une grille de carrés = nombre 2020 (couleur de
    la catégorie) + pertes 1980->2020 (gris), avec le label et le delta. Ordre majeurs->locaux.
    Couleurs relevées dans le VBA (jaune/orange/magenta/navy)."""
    gris = "#BFBFBF"   # RGB(191,191,191) du VBA
    gap = 3
    larg = 4 * taille + 3 * gap   # grille 4 colonnes (comme le gabarit des « locaux »)
    lignes = []
    for c in cats:
        code, n20, delta = c["code"], c["n2020"], c["delta"]
        coul = _CENTRA_COUL.get(code, "#999")
        lib = _CENTRA_LIB.get(code, c.get("libelle", ""))
        pertes = -delta if delta < 0 else 0
        sq = (f'<span style="width:{taille}px;height:{taille}px;border-radius:2px;'
              'background:{bg};"></span>')
        # Les carrés colorés (2020) remplissent la grille 4 cols ; les pertes (gris) démarrent
        # sur une NOUVELLE ligne, sous les colorés (comme la cible : gris sous le mauve, pas à côté).
        colores = "".join(sq.format(bg=coul) for _ in range(n20))
        saut = ('<span style="flex-basis:100%;height:0;"></span>' if pertes else "")
        gris_sq = "".join(sq.format(bg=gris) for _ in range(pertes))
        carres = colores + saut + gris_sq
        d = f"+{delta}" if delta > 0 else str(delta)
        lignes.append(
            '<div style="display:flex;align-items:center;gap:10px;">'
            '<div style="flex:1;text-align:right;line-height:1.12;">'
            f'<div style="font-size:8pt;color:#5a6472;">{lib}</div>'
            f'<div style="font-size:13pt;font-weight:700;color:#333;">{d}</div></div>'
            f'<div style="flex:0 0 {larg}px;display:flex;flex-wrap:wrap;gap:{gap}px;'
            f'align-content:center;">{carres}</div></div>')
    return ('<div style="display:flex;flex-direction:column;gap:7px;justify-content:center;'
            'height:100%;font-family:Arial;">' + "".join(lignes) + '</div>')


def zan_bilan(annees, conso, annee_scission, tendance, annees_proj,
              largeur=400, hauteur=200):
    """Bilan ZAN (Fon1 bloc 3) : consommation annuelle d'ENAF (ha, barres vertes
    observées 2011-2020 / 2021-2023) et consommation cumulée (axe secondaire) :
    trait noir plein sur l'observé, pointillé gris sur la projection (tendance).
    """
    mg, md, mh, mb = 30, 34, 24, 26  # mh élargi : place pour les titres d'axe au-dessus des ordonnées
    toutes = list(annees) + list(annees_proj)
    w = largeur - mg - md
    h = hauteur - mh - mb
    vmax = (max(conso) * 1.15) or 1
    n = len(toutes)
    gc = w / n
    bw = gc * 0.66
    X = lambda i: mg + i * gc + (gc - bw) / 2
    Y = lambda v: mh + h - h * v / vmax
    c_obs = "#2E8B57"   # vert foncé 2011-2020
    c_rec = "#9BD4A8"   # vert clair 2021-2023
    c_proj = "#BFBFBF"  # gris : projection 2024-2030 (au rythme tendanciel)
    s = [f'<svg viewBox="0 0 {largeur} {hauteur}" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="Arial" width="100%" height="100%">']
    # titres d'axe calés juste au-dessus de chaque ordonnée (gauche = annuel, droite = cumulé)
    s.append(f'<text x="{mg}" y="7" font-size="5.5" fill="#555">Consommation</text>')
    s.append(f'<text x="{mg}" y="14" font-size="5.5" fill="#555">annuelle en ha</text>')
    s.append(f'<text x="{mg+w}" y="7" text-anchor="end" font-size="5.5" fill="#555">Consommation</text>')
    s.append(f'<text x="{mg+w}" y="14" text-anchor="end" font-size="5.5" fill="#555">cumulée en ha</text>')
    # cumul (axe secondaire) : observé puis + tendance sur la projection
    cumul, acc = [], 0.0
    for i, _an in enumerate(toutes):
        acc += conso[i] if i < len(annees) else tendance
        cumul.append(acc)
    cmax = (max(cumul) * 1.05) or 1
    Yc = lambda v: mh + h - h * v / cmax
    # grille + axe gauche (annuel)
    pas = 10 if vmax <= 45 else 20
    g = 0
    while g <= vmax:
        s.append(f'<line x1="{mg}" y1="{Y(g):.1f}" x2="{mg+w:.0f}" y2="{Y(g):.1f}" stroke="#eee" stroke-width="0.5"/>')
        s.append(f'<text x="{mg-3}" y="{Y(g)+2:.1f}" text-anchor="end" font-size="6.5" fill="#999">{g:.0f}</text>')
        g += pas
    # barres annuelles observées (2011-2023)
    for i, an in enumerate(annees):
        v = conso[i]
        col = c_obs if an < annee_scission else c_rec
        s.append(f'<rect x="{X(i):.1f}" y="{Y(v):.1f}" width="{bw:.1f}" '
                 f'height="{mh+h-Y(v):.1f}" fill="{col}"/>')
    # barres de projection grises (2024-2030) au rythme tendanciel (comme la cible)
    for k, an in enumerate(annees_proj):
        i = len(annees) + k
        s.append(f'<rect x="{X(i):.1f}" y="{Y(tendance):.1f}" width="{bw:.1f}" '
                 f'height="{mh+h-Y(tendance):.1f}" fill="{c_proj}"/>')
    # cumul : plein (observé) puis pointillé (projection)
    io = len(annees)
    poly_obs = " ".join(f"{X(i)+bw/2:.1f},{Yc(cumul[i]):.1f}" for i in range(io))
    s.append(f'<polyline points="{poly_obs}" fill="none" stroke="#111" stroke-width="1.6"/>')
    poly_proj = " ".join(f"{X(i)+bw/2:.1f},{Yc(cumul[i]):.1f}" for i in range(io - 1, n))
    s.append(f'<polyline points="{poly_proj}" fill="none" stroke="#9aa0a6" stroke-width="1.6" stroke-dasharray="4 3"/>')
    # axe droit (cumulé) : échelle propre à pas de 50 (0, 50 ... comme la cible)
    pas_c = 50 if cmax <= 500 else 100
    cv = 0
    while cv <= cmax:
        s.append(f'<text x="{mg+w+3:.0f}" y="{Yc(cv)+2:.1f}" font-size="6.5" fill="#777">{cv:.0f}</text>')
        cv += pas_c
    # axe des années (tous les 3 ans)
    for i, an in enumerate(toutes):
        if an % 3 == 0 or i == n - 1:
            s.append(f'<text x="{X(i)+bw/2:.1f}" y="{mh+h+10:.0f}" text-anchor="middle" '
                     f'font-size="6" fill="#666">{an}</text>')
    # légende
    items = [("2011-2020", c_obs, "bar"), ("2021-2023", c_rec, "bar"),
             ("Tendance", "#111", "ln"), ("Tendance 2011-2020", "#9aa0a6", "dash")]
    lx = mg
    for nom, col, kind in items:
        if kind == "bar":
            s.append(f'<rect x="{lx:.0f}" y="{hauteur-9:.0f}" width="7" height="7" fill="{col}"/>')
        else:
            dash = ' stroke-dasharray="3 2"' if kind == "dash" else ""
            s.append(f'<line x1="{lx:.0f}" y1="{hauteur-5:.0f}" x2="{lx+10:.0f}" y2="{hauteur-5:.0f}" stroke="{col}" stroke-width="1.6"{dash}/>')
        off = 10 if kind != "bar" else 10
        s.append(f'<text x="{lx+off:.0f}" y="{hauteur-3:.0f}" font-size="6.2" fill="#444">{nom}</text>')
        lx += 20 + len(nom) * 3.5
    s.append("</svg>")
    return "".join(s)
