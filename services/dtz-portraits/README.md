# dtz-portraits

Service de génération des **portraits de territoires** (phase 1), reproduction en
Python du classeur `Doc_territoire.xlsm` (client CRBFC, service DPDP). Un portrait est
une fiche de 13 pages A4 paysage (garde + 12 pages thématiques : population, économie,
armature, foncier, logement, environnement, mobilités), produite en HTML (web) et en
PDF (impression Chrome headless).

Le **code** est générique et vit ici. Les **données** du territoire (chiffres, cartes
QGIS pré-rendues, référentiel) sont montées en volume (`PORTRAITS_DATA`) et ne sont pas
versionnées (données clientes).

## Modèle de données

Chaque fichier source (`data/chiffres/*.xlsx`) est à la maille commune, avec quatre
colonnes de rattachement `Code_EPCI / Code_SCOT / Code_TSF / Code_DAT`. La valeur d'un
territoire pour un indicateur = somme de l'indicateur sur ses communes (transcription
exacte des formules `SUMPRODUCT(...)` du classeur). Mapping niveau -> colonne : EPCI,
SCoT, TSF, TEA (voir `app/portraits/config.py`).

## Rendu

Deux couches superposées sur une grille 14x36 (zone utile A1:N36 du classeur) :

- **données** : cartes placées aux zones VBA, graphiques SVG reconstruits, tableaux ;
- **texte** : titres, sources, pastilles, légendes et valeurs relevés des dessins du
  classeur (`data/layout_textboxes.json`), posés aux positions exactes.

## IA souveraine

Le commentaire éditorial démographique (ex-appel Gemini du VBA) est produit par la
stack souveraine Dataizen (proxy ollama du gpu-controller, modèle qwen3.5), dans la
langue de l'instance. Le GPU pouvant être endormi (cold-start), le service **réveille**
le GPU dès l'ouverture du picker et au début de chaque génération (`POST /warm` /
`ia.prechauffer()`), **réessaie** jusqu'à `PORTRAITS_IA_WAIT_S`, puis retombe sur une
synthèse déterministe pour ne jamais bloquer la fiche. Sans `OLLAMA_URL`, c'est le repli
déterministe qui s'applique. Aucune clé en dur.

Les narratifs **value-dépendants** des autres pages (mobilités, GES, richesse, armature,
foncier, population) sont, eux aussi, mis en forme par l'IA souveraine : `ia.reformuler()`
prend le constat déjà calculé par les formules du classeur et le reformule de façon
éditoriale **à chiffres constants** (prompt strict : aucune valeur inventée ni modifiée).
La **formule déterministe reste le repli** (`PORTRAITS_IA_EDITO_WAIT_S`, plus court que le
budget démographique). Garde anti cold-start : si le commentaire démographique a dû
retomber en repli (GPU endormi), les reformulations des blocs suivants partent directement
sur leur formule, sans réattendre le GPU à chaque bloc.

## API

| Méthode | Route | Rôle |
|--------|-------|------|
| GET  | `/health` | sonde de vie + volumétrie du référentiel |
| POST | `/warm` | réveille le GPU de l'IA (best effort) |
| GET  | `/` | picker (niveau + territoire) + bouton Générer |
| GET  | `/portrait?niveau=&code=` | portrait HTML (images servies en relatif) |
| GET  | `/pdf?niveau=&code=` | portrait en PDF |
| GET  | `/carte/{couche}/{fichier}` | image de carte (sert le volume data) |

## Développement local

```bash
pip install -r requirements.txt
PORTRAITS_DATA=/chemin/vers/les/donnees uvicorn app.main:app --reload --port 8000
```

Sans `OLLAMA_URL`, l'IA n'est pas appelée (repli déterministe), pratique hors du vRack.

## Conteneur

```bash
docker build -t dtz-portraits .
docker run --rm -p 8000:8000 \
  -v /chemin/vers/les/donnees:/data/portraits:ro \
  --env-file dtz-portraits.env dtz-portraits
```

## Déploiement (cible)

Container dédié sur dtz-core (réseau `dtz`), modelé sur `dtz-rag`, route
`portraits.<public_domain>` pour l'instance ici2050. En phase 2, les sources
(chiffres, cartes) deviennent des jeux CKAN de l'instance et le service lit le
datastore ; le portail expose le bouton de génération et peut intégrer la fiche.
