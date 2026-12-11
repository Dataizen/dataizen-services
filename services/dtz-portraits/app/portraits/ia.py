"""Commentaire éditorial par l'IA souveraine Dataizen.

Remplace l'appel Gemini du classeur (Sub EnvoyerDonneesVersGemini) : même rôle,
même prompt « expert territorial, 3 à 4 phrases », mais la génération passe par la
stack souveraine Dataizen (proxy ollama du gpu-controller, modèle qwen3.5), si bien
que les données du territoire ne quittent plus l'infrastructure Dataizen.

Réveil GPU : le modèle de chat tourne sur un GPU qui peut être ENDORMI (cold-start
OVH 1 à 3 min). Le proxy renvoie alors 502/503 « gpu_not_ready » ou un contenu vide.
On RÉESSAIE jusqu'à un budget d'attente (config.IA_WAIT_S), puis on retombe sur la
synthèse déterministe (gabarit K28) : le portrait n'est jamais bloqué. `prechauffer()`
permet de lancer le réveil en tâche de fond pendant que le reste se calcule.

Aucune clé en dur. Modelé sur le llm.py de dtz-rag (think=false pour éviter le
`content` vide de qwen3.5, modèle à raisonnement)."""
import json
import logging
import threading
import time
import urllib.request
import urllib.error

from . import config

log = logging.getLogger("dtz-portraits.ia")

# Prompt système repris du VBA (orienté expert territorial, 3 à 4 phrases).
_SYS = {
    "fr": ("Agis en tant qu'expert en analyse territoriale et démographique. "
           "À partir des données fournies (pyramide des âges en 2022 et évolution sur "
           "trois classes d'âge : moins de 25 ans, 25-64 ans et 65 ans et plus, entre "
           "1999, 2022 et la projection 2050), rédige une synthèse analytique et "
           "objective, CONCISE, en 2 à 3 phrases courtes (350 caractères maximum, la "
           "place est limitée), pour le portrait de territoire. Mets en évidence les "
           "dynamiques clés : vieillissement, part des actifs, jeunesse. Réponds "
           "uniquement par la synthèse, sans titre ni préambule."),
    "en": ("Act as an expert in territorial and demographic analysis. From the data "
           "provided (2022 age pyramid and the change across three age groups: under 25, "
           "25-64 and 65+, between 1999, 2022 and the 2050 projection), write a CONCISE "
           "analytical and objective summary of 2 to 3 short sentences (350 characters "
           "maximum, space is limited) for the territory profile. Highlight the key "
           "dynamics: ageing, share of working-age population, youth. Reply with the "
           "summary only, no title or preamble."),
    "pt": ("Age como especialista em análise territorial e demográfica. A partir dos "
           "dados fornecidos (pirâmide etária em 2022 e evolução de três faixas etárias: "
           "menos de 25 anos, 25-64 anos e 65 anos ou mais, entre 1999, 2022 e a "
           "projeção 2050), redige uma síntese analítica e objetiva, CONCISA, em 2 a 3 "
           "frases curtas (350 caracteres no máximo, o espaço é limitado) para o retrato "
           "do território. Destaca as dinâmicas-chave: envelhecimento, peso dos ativos, "
           "juventude. Responde apenas com a síntese."),
}


# Reformulation éditoriale des narratifs value-dépendants (mobilités, GES, richesse...).
# Le classeur d'origine faisait rédiger ces phrases par Gemini à partir des chiffres ; on
# reprend ce rôle avec l'IA souveraine, MAIS en garde-fou strict : l'IA ne fait que
# reformuler un constat déjà calculé (formules du classeur), sans jamais inventer ni altérer
# une valeur. La formule déterministe reste le repli (GPU endormi, IA non configurée, erreur).
_SYS_REFORMULE = {
    "fr": ("Tu es un expert en analyse territoriale qui rédige un portrait de territoire. "
           "On te donne un constat factuel déjà chiffré. Reformule-le de façon fluide, "
           "professionnelle et éditoriale, en 1 à 2 phrases. IMPÉRATIF : conserve EXACTEMENT "
           "les mêmes chiffres, pourcentages, unités, noms et le même sens ; n'ajoute aucune "
           "valeur, n'en retire aucune, n'en invente aucune, ne fais aucun calcul. Quand le "
           "constat compare à une moyenne ou une référence, présente-la comme une VALEUR "
           "(« la moyenne régionale est de X % », « la moyenne régionale (X %) »), JAMAIS "
           "comme un écart : n'écris jamais « supérieur/inférieur de X % » ni « dépasse de "
           "X % » ni « d'environ X % » après un verbe de comparaison, car cela se lirait "
           "comme un écart alors que X est la valeur de référence. Réponds uniquement par "
           "la reformulation, sans guillemets, sans titre ni préambule."),
    "en": ("You are an expert in territorial analysis writing a territory profile. You are "
           "given a factual, already-quantified statement. Rephrase it fluently and "
           "editorially in 1 to 2 sentences. CRITICAL: keep EXACTLY the same figures, "
           "percentages, units, names and meaning; do not add, remove or invent any value, "
           "and do no arithmetic. When the statement compares to an average or reference, "
           "present it as a VALUE ('the regional average is X%', 'the regional average "
           "(X%)'), NEVER as a gap: never write 'higher/lower by X%' or 'exceeds by X%', "
           "since X is the reference value, not a difference. Reply with the rephrasing "
           "only, no quotes, title or preamble."),
    "pt": ("És um especialista em análise territorial que redige um retrato de território. "
           "Recebes uma constatação factual já quantificada. Reformula-a de forma fluida e "
           "editorial, em 1 a 2 frases. IMPERATIVO: mantém EXATAMENTE os mesmos números, "
           "percentagens, unidades, nomes e sentido; não acrescentes, não retires nem "
           "inventes nenhum valor. Quando a constatação compara com uma média ou referência, "
           "apresenta-a como VALOR («a média regional é de X %», «a média regional (X %)»), "
           "NUNCA como diferença: nunca escrevas «superior/inferior em X %» nem «de cerca de "
           "X %», pois X é o valor de referência. Responde apenas com a reformulação, sem "
           "título nem preâmbulo."),
}


class _GpuWarming(Exception):
    """Le GPU démarre (cold-start) : réessayer plus tard."""


def _donnees_texte(pop, pyramide):
    """Assemble le texte de données injecté dans le prompt (comme PlageVersTexte)."""
    idx = {1990: 0, 1999: 1, 2009: 2, 2014: 3, 2022: 4, 2050: 5}
    lignes = ["=== CLASSES D'AGE (effectifs et parts) ==="]
    for an in (1999, 2022, 2050):
        i = idx[an]
        lignes.append(
            f"{an} : moins de 25 ans = {int(round(pop['moins25'][i]))} "
            f"({pop['parts']['moins25'][i]*100:.1f}%) ; "
            f"25-64 ans = {int(round(pop['a25_64'][i]))} "
            f"({pop['parts']['a25_64'][i]*100:.1f}%) ; "
            f"65 ans et plus = {int(round(pop['p65'][i]))} "
            f"({pop['parts']['p65'][i]*100:.1f}%) ; "
            f"total = {int(round(pop['total'][i]))}")
    lignes.append("=== PYRAMIDE DES AGES 2022 (par bande, hommes / femmes) ===")
    for b, h, f in zip(pyramide["bandes"], pyramide["hommes"], pyramide["femmes"]):
        lignes.append(f"{b} : H {int(round(h))} / F {int(round(f))}")
    return "\n".join(lignes)


def _chat_une_fois(messages, timeout=120):
    """Une tentative d'appel chat via le proxy ollama (think=false). Lève _GpuWarming
    si le GPU n'est pas prêt (502/503, erreur réseau, ou contenu vide)."""
    corps = json.dumps({
        "model": config.IA_MODELE, "stream": False, "think": False,
        "options": {"temperature": 0.4, "num_predict": 400},
        "messages": messages,
    }).encode("utf-8")
    req = urllib.request.Request(
        config.OLLAMA_URL + "/api/chat", data=corps, method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rep = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (502, 503):
            raise _GpuWarming(f"http {e.code}")
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise _GpuWarming(str(e))
    contenu = ((rep.get("message") or {}).get("content") or "").strip()
    if not contenu:
        raise _GpuWarming("réponse vide (GPU en démarrage)")
    return contenu


def _chat(messages, wait_s):
    """Appel chat avec reprise bornée sur réveil GPU (cold-start)."""
    debut = time.monotonic()
    while True:
        try:
            return _chat_une_fois(messages)
        except _GpuWarming:
            if time.monotonic() - debut >= wait_s:
                raise
            time.sleep(6)


def statut():
    """État de l'IA souveraine pour l'affichage (interroge le gpu-controller).

    etat : 'desactivee' (non configurée), 'prete' (modèle chargé), 'demarrage'
    (GPU qui se réveille / modèle en chargement), 'veille' (GPU endormi),
    'injoignable' / 'inconnu' (contrôleur non joignable ou URL de statut absente).
    """
    if not config.IA_ACTIVE:
        return {"etat": "desactivee"}
    if not config.IA_STATUS_URL:
        return {"etat": "inconnu"}
    try:
        with urllib.request.urlopen(config.IA_STATUS_URL, timeout=8) as r:
            s = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        log.info("statut IA injoignable : %s", e)
        return {"etat": "injoignable"}
    if s.get("model_loaded"):
        etat = "prete"
    elif s.get("wake_in_progress") or s.get("instance_status") == "ACTIVE":
        etat = "demarrage"
    else:
        etat = "veille"
    return {
        "etat": etat,
        "model_loaded": bool(s.get("model_loaded")),
        "wake_in_progress": bool(s.get("wake_in_progress")),
        "idle_minutes": s.get("idle_minutes"),
        "idle_timeout_minutes": s.get("idle_timeout_minutes"),
        "billing_remaining_minutes": s.get("billing_remaining_minutes"),
    }


def _signaler_gpu(source, detail=None):
    """Signale à dtz-rag que portraits a sollicité le GPU, pour que la raison apparaisse
    dans la page /gpu de la forge (dtz-portraits parle au gpu-controller en direct, donc
    dtz-rag ne la voit pas autrement). Best effort, en tâche de fond, jamais bloquant."""
    if not (config.RAG_EVENT_URL and config.RAG_WEBHOOK_TOKEN):
        return

    def _run():
        try:
            corps = json.dumps({
                "source": source,
                "instance": config.INSTANCE_NAME or None,
                "detail": detail,
            }).encode("utf-8")
            req = urllib.request.Request(
                config.RAG_EVENT_URL, data=corps, method="POST",
                headers={"Content-Type": "application/json",
                         "X-Dtz-Token": config.RAG_WEBHOOK_TOKEN})
            urllib.request.urlopen(req, timeout=8).read()
        except Exception as e:  # noqa: BLE001 - best effort, on ignore
            log.info("signalement GPU à dtz-rag échoué : %s", e)
    threading.Thread(target=_run, daemon=True).start()


def prechauffer(detail=None):
    """Lance, en tâche de fond et sans bloquer, un petit appel pour réveiller le GPU
    pendant que le portrait se calcule. À appeler tôt (ex. à l'ouverture du picker
    ou au début de la génération). Sans effet si l'IA n'est pas configurée.

    `detail` : si fourni (une génération réelle de portrait), on signale aussi la
    sollicitation à dtz-rag pour l'attribuer dans la page /gpu. Les préchauffages sans
    territoire (ouverture du picker) ne sont pas signalés, pour ne pas noyer la liste."""
    if not config.IA_ACTIVE:
        return
    if detail:
        _signaler_gpu("portrait de territoire", detail)

    def _run():
        try:
            _chat_une_fois([{"role": "user", "content": "ok"}], timeout=20)
        except Exception:  # noqa: BLE001 - best effort, on ignore
            pass
    threading.Thread(target=_run, daemon=True).start()


def reformuler(texte, lang=None, wait_s=None):
    """Reformulation éditoriale d'un constat factuel par l'IA souveraine, à chiffres constants.

    Retourne (texte, source) :
      - 'ia'         : reformulation produite par l'IA souveraine ;
      - 'repli'      : IA configurée mais indisponible (GPU endormi, erreur) -> constat d'origine ;
      - 'desactivee' : IA non configurée -> constat d'origine (comportement nominal).
    En repli/desactivee, on renvoie le constat d'origine INCHANGÉ (les chiffres exacts des
    formules du classeur), jamais une valeur approchée."""
    texte = (texte or "").strip()
    if not config.IA_ACTIVE or not texte:
        return texte, "desactivee"
    lang = (lang or config.IA_LANG or "fr").lower()
    sys = _SYS_REFORMULE.get(lang, _SYS_REFORMULE["fr"])
    budget = config.IA_EDITO_WAIT_S if wait_s is None else wait_s
    try:
        out = _chat([
            {"role": "system", "content": sys},
            {"role": "user", "content": texte},
        ], budget)
        return out.strip().strip('"').strip(), "ia"
    except _GpuWarming:
        return texte, "repli"
    except Exception as e:  # noqa: BLE001 - jamais bloquer la fiche
        log.warning("reformulation IA indisponible (%s) : constat d'origine", e)
        return texte, "repli"


def commentaire_demographique(pop, pyramide, lang=None, wait_s=None):
    """Synthèse démographique éditoriale (3 à 4 phrases).

    Retourne un couple (texte, source) où source vaut :
      - 'ia'          : texte produit par l'IA souveraine ;
      - 'repli'       : IA configurée mais indisponible (GPU endormi, erreur) -> synthèse
                        déterministe (gabarit K28). À SIGNALER à l'utilisateur ;
      - 'desactivee'  : IA non configurée -> synthèse déterministe (comportement nominal)."""
    repli = pop.get("commentaire_proj", "")
    if not config.IA_ACTIVE:
        return repli, "desactivee"
    lang = (lang or config.IA_LANG or "fr").lower()
    sys = _SYS.get(lang, _SYS["fr"])
    budget = config.IA_WAIT_S if wait_s is None else wait_s
    try:
        return _chat([
            {"role": "system", "content": sys},
            {"role": "user", "content": "Données :\n" + _donnees_texte(pop, pyramide)},
        ], budget), "ia"
    except _GpuWarming:
        log.warning("IA souveraine endormie au-delà de %ss : repli déterministe", budget)
        return repli, "repli"
    except Exception as e:  # noqa: BLE001 - jamais bloquer la fiche
        log.warning("IA souveraine indisponible (%s) : repli déterministe", e)
        return repli, "repli"
