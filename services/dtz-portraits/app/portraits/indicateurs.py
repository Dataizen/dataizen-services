"""Indicateurs par territoire : transcription des blocs de la feuille Extractions.

Chaque fonction reproduit, au chiffre près, un bloc du classeur. Les colonnes sont
repérées par position (comme les formules MATCH/INDEX du classeur), car les en-têtes
des fichiers sources sont parfois tronqués ou dupliqués.
"""
import pandas as pd

from . import sources

# Millésimes de la population historique (feuille structure_pop), dans l'ordre des colonnes.
ANNEES_HISTO = [1990, 1999, 2009, 2014, 2022]
ANNEE_PROJ = 2050


def population(niveau: str, code: str) -> dict:
    """Bloc Population (Extractions lignes 9 à 27).

    Retourne, par millésime : total, moins de 25 ans, 25 à 64 ans, 65 ans et plus,
    et les parts correspondantes. Inclut la projection 2050 (fichier dédié).
    """
    series = {"annees": ANNEES_HISTO + [ANNEE_PROJ],
              "moins25": [], "a25_64": [], "p65": [], "total": []}

    # Historique : structure_pop, 15 colonnes (5 millésimes x 3 classes), base col index 6.
    for i, _annee in enumerate(ANNEES_HISTO):
        base = 6 + i * 3
        m25, a, p = sources.somme("structure_pop", "Pop", niveau, code, [base, base + 1, base + 2])
        series["moins25"].append(m25)
        series["a25_64"].append(a)
        series["p65"].append(p)
        series["total"].append(m25 + a + p)

    # Projection 2050 : projection_pop_2050, colonnes 6,7,8.
    m25, a, p = sources.somme("projection_pop_2050", "Pop", niveau, code, [6, 7, 8])
    series["moins25"].append(m25)
    series["a25_64"].append(a)
    series["p65"].append(p)
    series["total"].append(m25 + a + p)

    # Parts (Extractions lignes 18-20) : classe / total de l'année.
    parts = {"moins25": [], "a25_64": [], "p65": []}
    for i in range(len(series["annees"])):
        tot = series["total"][i] or 1
        for cle in parts:
            parts[cle].append(series[cle][i] / tot)
    series["parts"] = parts

    # Commentaire projection 2022->2050 (reproduit la formule Extractions!K28).
    t22 = series["total"][4] or 1
    t50 = series["total"][5]
    var = (t50 - t22) / t22
    part_seniors = series["p65"][5] / (t50 or 1)
    series["commentaire_proj"] = (
        f"Entre 2022 et 2050, les projections prévoient une variation démographique de "
        f"{var:+.1%}".replace(".", ",") + ", avec une part de seniors atteignant "
        f"{part_seniors:.1%}".replace(".", ",") + " en 2050."
    )
    return series


def pyramide(niveau: str, code: str, bande: int = 5) -> dict:
    """Pyramide des âges (repartition_pop_age) : effectifs par âge, Hommes et Femmes.

    Hommes : colonnes 7 à 107 (âges 0 à 100). Femmes : colonnes 108 à 208.
    Regroupés en tranches de `bande` années.
    """
    sub = sources.communes("repartition_pop_age", "Age", niveau, code)
    import pandas as pd
    hommes_age, femmes_age = [], []
    for a in range(101):
        hommes_age.append(float(pd.to_numeric(sub.iloc[:, 7 + a], errors="coerce").sum()))
        femmes_age.append(float(pd.to_numeric(sub.iloc[:, 108 + a], errors="coerce").sum()))

    bandes, h, f = [], [], []
    for debut in range(0, 101, bande):
        fin = min(debut + bande - 1, 100)
        bandes.append(f"{debut}-{fin}" if fin < 100 else "100+")
        h.append(sum(hommes_age[debut:fin + 1]))
        f.append(sum(femmes_age[debut:fin + 1]))
    # Du plus âgé (haut) au plus jeune (bas) pour l'affichage.
    return {"bandes": bandes[::-1], "hommes": h[::-1], "femmes": f[::-1]}


def economie(niveau: str, code: str) -> dict:
    """Décomposition des revenus (pcf), bloc Eco1. Colonnes repérées par position."""
    # iloc : solidarités AL=37, retraites Z=25, patrimoine AD=29, navetteurs AH=33,
    #        tourisme AW=48, revenus G3G4 M=12, revenus G1G2 V=21, habitants BE=56
    s = sources.somme("pcf", "pcf", niveau, code,
                      [37, 25, 29, 33, 48, 12, 21, 56])
    solid, retr, patr, navet, tour, g3g4, g1g2, hab = s
    total = solid + retr + patr + navet + tour + g3g4 + g1g2
    return {
        "lignes": [
            ("Revenus de solidarités", solid),
            ("Revenus de retraites", retr),
            ("Revenus du patrimoine", patr),
            ("Revenus des navetteurs", navet),
            ("Revenus du tourisme", tour),
            ("Revenus productifs (G3/G4)", g3g4),
            ("Revenus présentiels (G1/G2)", g1g2),
        ],
        "total": total,
        "habitants": hab,
        "revenu_hab": total / hab if hab else 0,
    }


# Valeurs du schéma PRODUIRE/CAPTER/FIXER (Eco1), relevées des mêmes sources que le
# classeur. navetteurs.xlsx est pré-agrégé (1 ligne/EPCI) avec des colonnes par niveau
# (FS/FE = flux sortants/entrants d'actifs) -> on prend la moyenne du groupe (constante).
_NAVET_COLS = {"EPCI": (4, 6), "TSF": (7, 9), "TEA": (10, 12), "SCoT": (13, 15)}


def economie_infographie(niveau: str, code: str) -> dict:
    """Valeurs posées sur le schéma de circulation des richesses (Eco1).

    emplois productifs (G3G4) / présentiels (G1G2), total capté des résidents,
    richesse portée par le tourisme (pcf), et flux d'actifs sortants / entrants
    (navetteurs.xlsx). Validé Grand Dole : 4361 / 18849 / 534 M€ / 5727 / 7664."""
    prod, pres, capte, tour = sources.somme("pcf", "pcf", niveau, code, [6, 15, 41, 48])
    # Évolution 2008-2021 des emplois (pcf : col. 10 = taux G3G4, col. 19 = taux G1G2),
    # agrégée en moyenne pondérée par le volume d'emplois 2021 (= taux exact pour un EPCI,
    # une seule ligne). Validé Grand Dole : -16% (productifs) / 6% (présentiels).
    pcf = sources.communes("pcf", "pcf", niveau, code)
    def taux_pondere(col_taux, col_emploi):
        t = pd.to_numeric(pcf.iloc[:, col_taux], errors="coerce")
        w = pd.to_numeric(pcf.iloc[:, col_emploi], errors="coerce")
        m = t.notna() & w.notna() & (w != 0)
        return float((t[m] * w[m]).sum() / w[m].sum()) if m.any() else None
    sub = sources.communes("navetteurs", "navetteurs", niveau, code)
    cfs, cfe = _NAVET_COLS.get(niveau, (4, 6))
    def moy(col):
        s = pd.to_numeric(sub.iloc[:, col], errors="coerce").dropna()
        return float(s.mean()) if len(s) else None
    return {"emplois_productifs": prod, "emplois_presentiels": pres,
            "capte": capte, "tourisme": tour,
            "evol_productifs": taux_pondere(10, 6), "evol_presentiels": taux_pondere(19, 15),
            "actifs_sortants": moy(cfs), "actifs_entrants": moy(cfe)}


# Armature : code pole_anct -> libellé, du plus structurant au plus local.
# (validé Belfort 2020 : 1 majeur / 0 structurant / 4 intermédiaires / 15 locaux)
ARMATURE_CATS = [(4, "centre majeur"), (3, "centre structurant"),
                 (2, "centre intermédiaire"), (1, "centre local")]


def armature(niveau: str, code: str) -> dict:
    """Armature territoriale (armature.xlsx) : nombre de centres par catégorie en
    1980 et 2020, et nombre de communes hors armature. Sert le waffle et l'histogramme
    d'évolution de la page Arm1."""
    import pandas as pd
    sub = sources.communes("armature", "armature", niveau, code)

    def compte(col):
        v = pd.to_numeric(sub[col], errors="coerce")
        return {cat: int((v == cat).sum()) for cat, _ in ARMATURE_CATS}

    c20, c80 = compte("pole_anct_2020"), compte("pole_anct_1980")
    cats = [{"code": cat, "libelle": lib, "n2020": c20[cat], "n1980": c80[cat],
             "delta": c20[cat] - c80[cat]} for cat, lib in ARMATURE_CATS]
    hors = int((pd.to_numeric(sub["pole_anct_2020"], errors="coerce") == 0).sum())
    v80 = pd.to_numeric(sub["pole_anct_1980"], errors="coerce").fillna(0)
    v20 = pd.to_numeric(sub["pole_anct_2020"], errors="coerce").fillna(0)
    return {"categories": cats, "hors_armature": hors, "total_communes": int(len(sub)),
            "total_1980": int((v80 >= 1).sum()), "total_2020": int((v20 >= 1).sum()),
            # communes devenues des centralités (0 -> catégorie) et centres ayant perdu une
            # catégorie de centralité (baisse en restant dans l'armature).
            "devenues": int(((v80 == 0) & (v20 >= 1)).sum()),
            "perdues_categorie": int(((v80 >= 1) & (v20 >= 1) & (v20 < v80)).sum())}


def part_armature(niveau: str, code: str) -> dict:
    """Part des communes constituant un pôle de l'armature, par EPCI : distribution régionale
    (rang, 113 EPCI) + part du territoire courant + moyenne régionale (Arm1 bloc 1)."""
    df = sources.charger("armature")
    pole = pd.to_numeric(df["pole (0/1)"], errors="coerce")
    ep = df["Code_EPCI"].map(sources._norm)
    parts = pole.groupby(ep).mean()
    paires = sorted((float(v), c) for c, v in parts.items() if pd.notna(v))
    valeurs = [v for v, _ in paires]
    moyenne = sum(valeurs) / len(valeurs) if valeurs else 0.0
    cible = None
    if niveau == "EPCI":
        cn = sources._norm(code)
        for i, (_, c) in enumerate(paires):
            if c == cn:
                cible = i
                break
    return {"valeurs": valeurs, "cible": cible,
            "cible_valeur": valeurs[cible] if cible is not None else None, "moyenne": moyenne}


def armature_poids(niveau: str, code: str) -> dict:
    """Poids démographique et économique des communes de l'armature (Arm1 bloc 3) :
    part des habitants et des emplois du territoire concentrés dans les pôles de l'armature
    en 2009 et 2021, et l'évolution (en points) entre les deux dates (armature.xlsx)."""
    import pandas as pd
    sub = sources.communes("armature", "armature", niveau, code)

    def part(num, den):
        d = pd.to_numeric(sub[den], errors="coerce").sum()
        n = pd.to_numeric(sub[num], errors="coerce").sum()
        return float(n / d) if d else 0.0

    ph09, ph21 = part("Pop_arm_09", "Pop2009"), part("Pop_arm_21", "Pop2021")
    pe09, pe21 = part("Emp_arm_09", "Emp2009"), part("Emp_arm_21", "Emp2021")
    return {"part_hab": ph21, "part_emp": pe21,
            "evol_hab": ph21 - ph09, "evol_emp": pe21 - pe09}


def occupation_logement(niveau: str, code: str) -> dict:
    """Adéquation taille des logements / taille des ménages (adq_lgt.xlsx).

    Matrice 5x5 : lignes = taille du logement (T1..T5), colonnes = taille du ménage
    (1 à 5 personnes). Valeur = nombre de logements, sommé sur les communes du territoire.
    La diagonale correspond à l'adéquation (ex. T3 pour 3 personnes)."""
    import pandas as pd
    sub = sources.communes("adq_lgt", "adq_lgt", niveau, code)
    tailles = ["T1", "T2", "T3", "T4", "T5"]
    personnes = [1, 2, 3, 4, 5]
    matrice = [[int(pd.to_numeric(sub[f"{t}-{p}P"], errors="coerce").sum())
                for p in personnes] for t in tailles]
    total = sum(sum(r) for r in matrice)
    # Parc de logements (lgtcom.xlsx) : total, résidences principales/secondaires, vacants,
    # maisons/appartements, sommés sur les communes du territoire (source du texte d'intro).
    parc = sources.communes("lgtcom", "lgtcom", niveau, code)

    def _s(col):
        return int(pd.to_numeric(parc[col], errors="coerce").sum())

    parc_lgt = {"total": _s("lgt_2022"), "rp": _s("RP_2022"), "rs": _s("RS_2022"),
                "vac": _s("VAC_2022"), "maisons": _s("MAI"), "appartements": _s("APPT")}
    # Faible taux d'occupation (= sous-occupation) : grands logements peu peuplés, part du parc
    # occupé. Formule du classeur (Extractions C169) = (T4·1P + T5·1P + T5·2P) / total matrice.
    faible = ((matrice[3][0] + matrice[4][0] + matrice[4][1]) / total) if total else 0.0
    return {"tailles": tailles, "personnes": personnes, "matrice": matrice, "total": total,
            "parc": parc_lgt, "faible_occupation": faible}


def foncier_surfaces(niveau: str, code: str) -> dict:
    """Surfaces bâties économiques (copernicus), 1975 à 2030, pour l'aire de Fon1.

    Colonnes M, V, AE, AN, AW, BF, BO, BX, CG, CP, CY, DH (pas de 9 colonnes).
    """
    annees = list(range(1975, 2031, 5))
    cols = [12 + 9 * i for i in range(len(annees))]  # M=12 (iloc), +9 par millésime
    vals = sources.somme("copernicus", "copernicus", niveau, code, cols)
    return {"annees": annees, "surfaces": vals}


# --- Fon1 bloc 1 : surfaces bâties empilées par catégorie (Graphique 21) ----------
FONCIER_ANNEES = list(range(1975, 2021, 5))  # 1975..2020 (le graphique s'arrête en 2020)


def _col_cop(sub, prefixe, annee):
    """Nom de colonne copernicus (les millésimes ne sont pas nommés uniformément)."""
    for nom in (f"{prefixe}{annee}", f"{prefixe}_{annee}"):
        if nom in sub.columns:
            return nom
    raise KeyError(f"{prefixe}{annee}")


def foncier_series(niveau: str, code: str) -> dict:
    """Surfaces bâties (ha) par catégorie et millésime 1975-2020 (copernicus).

    3 séries empilées : centre-ville (ha_cv), économiques (ha_eco), autres (ha_autres).
    Validé au chiffre près contre le cache du classeur (Belfort 1975 = 55,7 / 147,5 / 318,2).
    """
    sub = sources.communes("copernicus", "copernicus", niveau, code)

    def serie(prefixe):
        return [float(pd.to_numeric(sub[_col_cop(sub, prefixe, a)], errors="coerce").sum())
                for a in FONCIER_ANNEES]

    return {"annees": FONCIER_ANNEES,
            "centre_ville": serie("ha_cv"),
            "economiques": serie("ha_eco"),
            "autres": serie("ha_autres")}


# --- Classement régional des EPCI (Eco2 et Fon1 bloc 2) ---------------------------
def _classement_epci(fichier: str, col_valeur: str, niveau: str, code: str,
                     feuille: str | None = None) -> dict:
    """Classe tous les EPCI de la région sur un indicateur (fichier à 1 ligne/EPCI).

    Retourne les valeurs triées (croissant) et l'indice de l'EPCI courant (ou None
    si le territoire n'est pas un EPCI : l'indicateur n'existe qu'à cette maille).
    """
    df = sources.charger(fichier, feuille)
    s = pd.to_numeric(df[col_valeur], errors="coerce")
    codes = df["Code_EPCI"].map(sources._norm)
    paires = sorted((float(v), c) for v, c in zip(s, codes) if pd.notna(v))
    valeurs = [v for v, _ in paires]
    cible = None
    if niveau == "EPCI":
        cn = sources._norm(code)
        for i, (_, c) in enumerate(paires):
            if c == cn:
                cible = i
                break
    return {"valeurs": valeurs, "cible": cible,
            "cible_valeur": valeurs[cible] if cible is not None else None}


def menages_par_ha(niveau: str, code: str) -> dict:
    """Nombre de ménages accueillis par hectare consommé 2009-2021 (artif_menages),
    classement régional des EPCI avec l'EPCI courant en surbrillance (Fon1 bloc 2)."""
    return _classement_epci("artif_menages", "nb menage / ha conso", niveau, code)


def desequilibre_actifs(niveau: str, code: str) -> dict:
    """Part des emplois productifs (part_empl_prod), classement régional des EPCI
    avec l'EPCI courant en surbrillance (Eco2 bloc 2)."""
    return _classement_epci("part_empl_prod", "Part emplois productifs", niveau, code)


def richesse_retenue(niveau: str, code: str) -> dict:
    """Richesse retenue par la consommation en GMS alimentaires, pour 100 € de richesse
    présente (rich_ret). Valeur du territoire + moyenne régionale (Eco3 bloc 4, texte
    éditorial value-dépendant du classeur : « ... est en moyenne de X € ... supérieure/
    inférieure à la moyenne régionale (Y €). »)."""
    df = sources.charger("rich_ret")
    col = "Richesses retenues pour 100e de richesse présente"
    s = pd.to_numeric(df[col], errors="coerce")
    moyenne = float(s.mean())
    valeur = None
    if niveau == "EPCI":
        codes = df["Code_EPCI"].map(sources._norm)
        m = s[codes == sources._norm(code)]
        if len(m):
            valeur = float(m.iloc[0])
    return {"valeur": valeur, "moyenne": moyenne}


def ges_emissions(niveau: str, code: str) -> dict:
    """Émissions de GES par habitant (ges.xlsx, source ATMO-INSEE/OPTEER). Valeur du
    territoire + moyenne régionale (Env1 bloc GES, texte éditorial value-dépendant :
    « ... sont estimées à X tCO2e, ce qui le situe au-dessus/au-dessous de la moyenne
    régionale. »). Même convention de moyenne que richesse_retenue (moyenne simple des EPCI)."""
    df = sources.charger("ges")
    col = "Emissions de GES par habitant"
    s = pd.to_numeric(df[col], errors="coerce")
    moyenne = float(s.mean())
    valeur = None
    if niveau == "EPCI":
        codes = df["Code_EPCI"].map(sources._norm)
        m = s[codes == sources._norm(code)]
        if len(m):
            valeur = float(m.iloc[0])
    return {"valeur": valeur, "moyenne": moyenne}


def mobilite_deplacements(niveau: str, code: str) -> dict:
    """Mobilité domicile-travail (deplacements.xlsx, flux sortants OPSAM/ATMO BFC). Reproduit la
    formule Mob1 H206 du classeur :
      déplacements/adulte = Σ(Flux sortants) / Σ(nb adultes)   (cellule E207 = B205/E205)
      distance moyenne    = Σ(Distance totale) / Σ(Flux sortants)   (cellule B207 = B203/B205)
    comparées à la moyenne régionale (mêmes agrégats sur TOUTE la région, cellule B209)."""
    from . import config
    df = sources.charger("deplacements")

    def agg(sub):
        f = pd.to_numeric(sub["Flux sortants"], errors="coerce").sum()
        d = pd.to_numeric(sub["Distance totale des sortants"], errors="coerce").sum()
        a = pd.to_numeric(sub["nb adultes"], errors="coerce").sum()
        return f, d, a

    f, d, a = agg(df)                                   # agrégats région
    distance_region = (d / f) if f else None
    depl_adulte = distance = None
    col = config.NIVEAU_VERS_COLONNE.get(niveau)
    if col and col in df.columns:
        sub = df[df[col].map(sources._norm) == sources._norm(code)]
        if len(sub):
            ff, dd, aa = agg(sub)
            depl_adulte = (ff / aa) if aa else None
            distance = (dd / ff) if ff else None
    return {"depl_adulte": depl_adulte, "distance": distance, "distance_region": distance_region}


def mobilite_part_essence(niveau: str, code: str) -> dict:
    """Part du revenu des actifs consacrée au carburant (ess_part_revenu.xlsx, INSEE-ATMO BFC).
    Reproduit la formule Mob1 I216 : part = Σ(couts essence) / Σ(Revenus) (D216 = D215/D214),
    comparée à la moyenne régionale (mêmes agrégats sur toute la région, E216)."""
    from . import config
    df = sources.charger("ess_part_revenu")

    def part(sub):
        c = pd.to_numeric(sub["couts essence"], errors="coerce").sum()
        r = pd.to_numeric(sub["Revenus"], errors="coerce").sum()
        return (c / r) if r else None

    part_region = part(df)
    valeur = None
    col = config.NIVEAU_VERS_COLONNE.get(niveau)
    if col and col in df.columns:
        sub = df[df[col].map(sources._norm) == sources._norm(code)]
        if len(sub):
            valeur = part(sub)
    return {"part": valeur, "part_region": part_region}


# --- Fon1 bloc 3 : bilan ZAN (Graphique 31) ---------------------------------------
def zan_consommation(niveau: str, code: str) -> dict:
    """Consommation d'ENAF annuelle en ha (zan.xlsx, valeurs en m² -> ha).

    Observé 2011-2023 (Habitat + Activité + Infra), scindé 2011-2020 / 2021-2023,
    plus la tendance = rythme annuel moyen observé 2011-2020, projetée 2024-2030.
    Somme des EPCI rattachés au territoire (1 ligne pour un EPCI).
    """
    annees = list(range(2011, 2024))
    sub = sources.communes("zan", None, niveau, code)

    def total_an(y):
        return sum(float(pd.to_numeric(sub[f"{c} {y}"], errors="coerce").sum())
                   for c in ("Habitat", "Activité", "Infra")) / 1e4

    conso = [total_an(y) for y in annees]
    obs_2011_2020 = [v for y, v in zip(annees, conso) if y <= 2020]
    rythme = sum(obs_2011_2020) / len(obs_2011_2020) if obs_2011_2020 else 0.0
    annees_proj = list(range(2024, 2031))
    return {"annees": annees, "conso": conso, "annee_scission": 2021,
            "tendance": rythme, "annees_proj": annees_proj}
