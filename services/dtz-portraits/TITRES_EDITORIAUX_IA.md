# Titres éditoriaux à générer par l'IA souveraine (remplacent Gemini)

Dans le pipeline d'origine (CRBFC / Doc_territoire.xlsm), certains **titres de rubrique**
étaient générés par Gemini **par territoire** (titre éditorial dépendant des données), et
écrits par-dessus le titre générique du gabarit. Notre générateur affiche aujourd'hui le
**titre générique de repli** du gabarit. Cette liste recense les blocs où la cible montrait
un titre Gemini, pour une passe de génération éditoriale ultérieure avec l'IA souveraine.

Preuve du mécanisme : sur le bloc 4 d'Eco3, 3 territoires produits ont la variante éditoriale
(« ...FIXER LA RICHESSE PRODUITE... »), mais « CC du Pays de Lure » a gardé le titre générique
du gabarit (Gemini non appliqué là). Donc le gabarit porte un défaut, Gemini le remplace.

## Règle produit
- Décision Louis (bloc 3 Eco2, étendue à tous) : on garde pour l'instant le **titre fixe/générique**
  du gabarit sur toutes les pages. Les titres éditoriaux IA sont une **passe ultérieure**.
- Distinguer de ce qui est déjà généré depuis les données (pas Gemini) : le **texte** éditorial
  du bloc 4 Eco3 (« La richesse retenue... X € ... supérieure/inférieure à la moyenne régionale »)
  est reproduit à partir de `rich_ret` ; et les variantes conditionnelles du classeur (ex. ENAF
  Fon1, armature) sont pilotées par formule Excel, pas par Gemini.

## Blocs à titre éditorial IA (recensés pendant la revue)

| Page | Bloc | Titre générique affiché (repli gabarit) | Exemple de titre Gemini (cible) | Donnée qui doit piloter le titre |
|------|------|------------------------------------------|----------------------------------|----------------------------------|
| Eco2 | 3 | OCCUPATION DU FONCIER ECONOMIQUE | « LE FONCIER ECONOMIQUE EST ASSEZ PEU OCCUPE PAR DES ACTIVITES PRODUCTIVES » | part emplois productifs (part_empl_prod) ; seuil peu/assez/fortement occupé |
| Eco3 | 4 | CAPACITE DES TERRITOIRES A CAPTER LES CONSOMMATIONS DANS LES GRANDES ET MOYENNES SURFACES ALIMENTAIRES | « ...A CAPTER LES CONSOMMATIONS ET FIXER LA RICHESSE PRODUITE PAR CES CONSOMMATIONS » | richesse retenue (rich_ret) vs moyenne régionale |

## Blocs à titre FIXE confirmé (NE PAS générer par IA)
- Eco3 bloc 5 : « LES GRANDES ET MOYENNES SURFACES ALIMENTAIRES GROSSISSENT (EN SURFACE) MAIS LE
  CHIFFRE D'AFFAIRES EST EN BAISSE DEPUIS 2000 ». Identique sur les 4 territoires testés (Grand Dole,
  Grand Sénonais, Pays de Lure, Beaunois), codé en dur dans le drawing. NB : titre régional générique,
  parfois contredit par les données locales (Grand Dole : CA en hausse 126 → 235 M€).
- Arm1 blocs 1, 2, 3 : titres figés du gabarit (« QUELLE EST LA PART DES COMMUNES QUI CONSTITUE
  L'ARMATURE EN 2020 ? », « EVOLUTION DU NOMBRE DE CENTRES ENTRE 1980 ET 2020 », « L'ARMATURE DU
  TERRITOIRE S'EST-ELLE RENFORCEE ENTRE 2009 ET 2021 ? »). Pas de variante Gemini observée.

- Fon1 bloc 1 : titre « QUELLE EST LA CROISSANCE DU FONCIER BATI ENTRE 1975 ET 2020 » = **titre fixe**
  (métrique et millésimes constants pour tous les territoires). La cible n'a pas de « ? » : le JSON
  texte a été aligné (retrait du « ? »). Pas de variante Gemini sur le titre lui-même.

## Textes narratifs conditionnels (pilotés par la donnée, pas un titre)
- Arm1 bloc 3, 2e paragraphe : « Les habitants ont tendance à se diffuser / l'armature tend à
  concentrer... ». Variante choisie selon le signe de l'évolution de la part d'habitants dans
  l'armature (2009→2021). Reproduit par formule dans `_c_arm1` ; candidat à une reformulation IA
  éditoriale ultérieure (nuance du propos), mais pas bloquant.
- **Fon1 bloc 1, narratif** (« Le territoire a vu sa surface bâtie doubler entre 1975 et 2020...
  Les surfaces correspondantes aux sites économiques... »). **Value-dépendant** (Gemini) : « doubler »
  dépend du ratio surface 2020/1975 (×2 pour Grand Dole, pourrait être ×1,5 ou ×3 ailleurs). NE PAS
  figer dans le JSON générique. Reste un placeholder suivi pour la passe IA. Calé en haut sous le titre.
- **Fon1 bloc 2, narratif ENAF** (« ...a accueilli N ménages par hectare... supérieur/inférieur à la
  moyenne régionale (M ménages)... efficace/peu efficace »). Déjà **reproduit par la donnée** dans
  `_c_fon1` : N = valeur EPCI, **M = moyenne des 113 EPCI (= round(mean) = 6 pour BFC)**, sens et
  qualificatif pilotés par N vs M. ⚠️ La cible affiche « 8 » : **erreur du run Gemini** (la vraie
  moyenne de la colonne `Donnees_graph` Page Fon1 = 5,98 → 6). Notre valeur fait foi.
- **Fon1 bloc 3, commentaire ZAN** (« ...stagnation / hausse / baisse de la consommation... »).
  Déjà reproduit par la donnée dans `_c_fon1` (compare rythme 2011-2020 vs 2021-2023).

## Lgt1 (page 9) — textes/données générés (vérif XLS)
- **Intro parc** (Extractions!H175) : `"Le territoire comptabilise {Total} logements ({MAI} maisons et {APPT} appartements). {RP} ... résidences principales. {RS} ... secondaires et {VAC} ... vacants."` Source = `lgtcom.xlsx` (lgt_2022/RP_2022/RS_2022/VAC_2022/MAI/APPT), sommé par commune. Généré dans `_c_lgt1` (pas Gemini).
- **Commentaire faible occupation** (Extractions!J169) : `"{round(C169*100)}% des logements ... faible taux d'occupation. A l'échelle de la région, ce taux est de 33%"` où `C169 = (T4·1P + T5·1P + T5·2P)/total matrice`. Grand Dole = 36% (la cible affiche 36% ✓). Repère régional 33% = constante fixe du classeur.
- **Tableau d'adéquation** : remplissages EXACTS du classeur, feu par |i-j| : 0 `#8ED973`, 1 `#DAF2D0`, 2 `#FCF97F`, 3 `#FFC000`, 4 `#F74F21`. Libellés « T5 et + » / « 5 pers. et + ». Cadre noir épais sur lignes T4 et T5+. Totaux ligne/colonne avec (%), pas de total général (case bas-droite vide).
- Titre « ADEQUATION ENTRE TAILLES DES LOGEMENTS ET TAILLE DES MENAGES » = fixe (JSON aligné : TAILLES pluriel).

## Faits données confirmés (vérif XLS Doc_territoire.xlsm)
- Fon1 bloc 1 (surfaces bâties) : la cible étiquette la **bande du sommet (bleu « autres »)** avec le
  **TOTAL empilé** (584 → 1076 ha) et **+84 %** (= croissance du total), pas la composante seule. Les
  deux autres bandes portent leur composante (147/256, 51/69). Reproduit dans `aires_empilees`.
- Fon1 bloc 3 (ZAN) : barres **grises de projection 2024-2030** au rythme tendanciel 2011-2020
  (constante `tendance`). Reproduit dans `zan_bilan`.

## Lgt2 (page 10) — infographie pleine page
- **Aucun texte à reconstruire** : toute la page est une image pré-rendue `etudelbc/<code>.jpg` (3999×2250, une par territoire, prestataire CREDOC/Leboncoin, insérée via Pilotage!F10). Chiffres, libellés, tableaux, graphes : tout est cuit dans le jpg. Seuls dynamiques : le titre de rubrique et le badge « 3 » (couche texte statique). Pour coller à la cible, remplacer le fichier jpg par la version du prestataire.

## Env1 (page 11) — textes/données générés (vérif XLS)
- **Commentaire GES** (bloc GES) : `"Les émissions de GES par habitants du territoire sont estimées à {V} tCO2e, ce qui le situe au-dessus/au-dessous de la moyenne régionale."` Source = `ges.xlsx` col « Emissions de GES par habitant ». Grand Dole = **18,7 tCO2e** ; **moyenne = moyenne simple des 113 EPCI = 9,2** (même convention que `richesse_retenue`) → « au-dessus ». Nouvel indicateur `ges_emissions`, généré dans `_c_env1` (pas Gemini). ⚠️ texte ABSENT du relevé JSON (était un dessin value-dépendant), reconstruit par la donnée.
- **Légendes étiage et GES** : reconstruites (`_LEG_ETIAGE`, `_LEG_GES`) car nos images sont recadrées sans légende. **Carte Eau (BRGM)** : légende « Indice de vulnérabilité » DÉJÀ cuite dans l'image → pas de légende ajoutée (sinon doublon ; `_LEG_EAU` non utilisé dans `_c_env1`).
- **Numérotation pastilles** : décision client = garder l'ordre du classeur (**1 étiage, 2 GES, 3 eau**), PAS l'ordre de la cible PDF (1 étiage, 2 eau, 3 GES). Positions identiques, seul le chiffre diffère.

## Page 12 — Env2 (PROSPECTIVE ENVIRONNEMENT, suite)

4 blocs, tous des **cartes pré-rendues** (Météo France DRIAS TRACC DREAL 2026, INSEE 2024) et des
**narratifs génériques régionaux** (identiques pour tous les territoires, pas de valeur dépendante) :
- bloc 4 CHALEUR DIURNE A 2050 ; bloc 5 SECHERESSE DES SOLS A 2050 (grande carte) ;
  bloc 6 EXPOSITION DES POPULATIONS AUX HAUSSES DE TEMPERATURES ? ; bloc 7 CROISSANCE DES PRECIPITATIONS.
- **Aucun texte value-dépendant** sur cette page : rien à régénérer par l'IA. Les 3 narratifs
  (« Le nombre de jours... », « Comme dans toute la région... », « La croissance des évènements... »)
  viennent du relevé, constants.
- **Numérotation pastilles** : même écart connu que Env1. Le classeur numérote **5 = Sécheresse (grande
  carte), 6 = Exposition**, la cible PDF l'inverse (5 = Exposition, 6 = Sécheresse). On garde l'ordre
  du classeur (décision page 11).
- Mise en page (pur positionnement) : le relevé fait chevaucher les colonnes gauche/droite sur la
  **col 8** (la source du bloc 4 débordait sur le bloc 5). Colonne gauche **élargie cols 4-8** +
  **marge droite 5mm** = gouttière verticale égale à la respiration d'1 ligne (15fr ≈ 4,95mm) entre
  blocs empilés ; colonne droite cols 9-14 ; pastilles 5/7 décalées d'1 col (titres suivent). Le
  texte de gauche (cols 4-8) reçoit un **retrait droit** (nouvelle option `padr` dans
  `_TB_GEOM_AJUST`) pour rester DANS la carte malgré la marge (sinon le fond se rétrécit mais pas le
  texte -> débordement). Bonus : « EXPOSITION DES POPULATIONS AUX » tient sur 1 ligne. `_rendu_texte`
  corrigé : une source sur 2 lignes (« ...DRIAS \nTRACC DREAL (2026) ») est regroupée dans un seul
  span cyan (évite la ligne vide fantôme et la 2e ligne rendue en bleu nuit).

## Page 13 — Mob1 (MOBILITES)

3 blocs. Cartes pré-rendues (OPSAM/ATMO BFC, INSEE-ATMO BFC) + **2 narratifs value-dépendants ABSENTS
du relevé** (comme le GES d'Env1), mais qui sont en fait des **FORMULES Excel** (feuille `Extractions`),
pas du Gemini -> reproduits au chiffre près (nouveaux indicateurs `mobilite_deplacements` et
`mobilite_part_essence`, générés dans `_c_mob1`) :
- **Bloc 2 (NOMBRE DE DEPLACEMENTS PAR ADULTE)** — formule `Extractions!H206` :
  `"...réalisent environ " & ROUND(flux/adultes,1) & " déplacements... distance moyenne de " &
  ROUND(distance_totale/flux,0) & " km... [inférieure/proche/supérieure] à... région (" & ROUND(reg,1) & " km)"`.
  Source `deplacements.xlsx` (G=Distance totale sortants, F=Flux sortants, H=nb adultes), agrégés par
  SUMPRODUCT sur les communes du territoire ; région = mêmes agrégats sur toute la BFC. Grand Dole =
  **0,7 dépl/adulte, 82 km, région 56,6 km → supérieure**. ⚠️ Le texte cible (1,3 / 31 / 31,4) est un
  VIEUX run : la formule + nos données OFER donnent d'autres chiffres, qui FONT FOI.
- **Bloc 3 (PART DES COUTS DE CARBURANT)** — formule `Extractions!I216` :
  `ROUND(couts_essence/revenus*100,1) & "% des revenus... consacrés aux déplacements. Ce chiffre est
  [inférieur/similaire/supérieur] à la moyenne régionale (environ " & reg & "%)"`. Source
  `ess_part_revenu.xlsx` (G=couts essence, H=Revenus). Grand Dole = **6,6 %, région 4,6 % → supérieur**.
  NB : la cible PDF du bloc 3 montrait un texte Gemini éditorial (« moyennes plutôt hautes... »), on
  reproduit la FORMULE factuelle du classeur (I216), cohérent avec la règle produit.
  NB2 : la col `Taux` (8,06 %) du fichier n'est PAS celle utilisée par la formule (qui fait couts/revenus).
- **Carte flux (bloc 1, `fluxpartant`)** : conforme au générateur. La macro VBA (`ImporterImage`) insère
  le PNG `1_sources_cartes\fluxpartant\<code>.png` **verbatim** via `Shapes.AddPicture` avec
  `LockAspectRatio`, mis à l'échelle pour tenir dans la zone **E7:I24** (shape `CARTE_FLUXPARTANT`, pilotée
  par la cellule Pilotage F8). Notre rendu fait exactement cela : CATALOGUE `fluxpartant` zone E7:I24,
  `<img object-fit:contain>` (ratio préservé, image entière). Aucune retouche côté Excel comme côté nous.
  La DONNÉE est bonne et les **seuils de légende sont déjà identiques à la cible** (0-10 / 10-100 / 100-1000 /
  1000-2000 / 2000-3988). L'écart visuel avec le PDF cible vient uniquement de la **source amont** : la cible
  a été produite depuis un export riche (fond ortho + détourage + couleurs saturées + légende incrustée),
  tandis que les PNG `fluxpartant` actuels sont une **ré-export dégradée du 25 sept 2025** (fond blanc, sans
  détourage, pâle). La matrice O-D et le projet cartographique de cette carte ne sont PAS dans le package
  (`deplacements.xlsx` = agrégat par commune d'origine, pas de paires O-D ; `doc_territoires.qgz` ne contient
  aucune couche flux ; carte produite côté client `C:\Users\ludovic.peters\...`). Conséquence : le jour où
  CRBFC re-exporte des `fluxpartant` riches, notre sortie les affiche richement sans toucher au code (insert
  verbatim, comme l'Excel). La légende HTML « Nombre de flux » du bloc 1 restaure juste celle incrustée que
  la ré-export dégradée a perdue.
- Mise en page (corrigée) : la pastille **2** était en col 10 (hors du bloc 2, qui démarre col 11),
  tirant le titre du bloc 2 sur le bloc 1 ; décalée en col 11 (titre recalé). Titre+source du bloc 1
  bornés cols 4-10 (padr) pour ne pas déborder. Gouttière verticale 5mm entre blocs 1 et 2, gouttière
  d'1 ligne entre le haut et le bloc 3, tops alignés.
