"""Petit serveur web : choix du territoire (niveau + liste) puis génération du portrait.

Lancement :
    cd app && python -m portraits.serveur        # http://localhost:8080
Routes :
    /                     formulaire (niveau + territoire) avec bouton Générer
    /portrait?niveau=&code=   portrait HTML (images servies en relatif)
    /carte/<couche>/<code>.<ext>   image de carte (sert data/cartes ou data/images)
    /pdf?niveau=&code=    téléchargement du PDF
"""
import io
import html as _html
from urllib.parse import urlparse, parse_qs, quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, referentiel, rendu, cartes, pdf

PORT = 8080


def _page_accueil():
    opts_niv = "".join(f'<option value="{n}">{n}</option>' for n in config.NIVEAUX)
    # données des listes par niveau, pour le menu dépendant
    import json
    data = {n: [{"code": str(i["code"]), "nom": i["nom"]} for i in referentiel.liste(n)] for n in config.NIVEAUX}
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<title>Portraits de territoires</title>
<style>
 body{{font-family:Arial,sans-serif;background:#0D2D52;color:#fff;display:flex;min-height:100vh;
      align-items:center;justify-content:center;margin:0}}
 .carte{{background:#fff;color:#111;padding:40px 48px;border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.3);width:460px}}
 h1{{color:#0D2D52;margin:0 0 4px;font-size:22px}} p.sub{{color:#666;margin:0 0 24px;font-size:13px}}
 label{{display:block;font-size:12px;font-weight:700;color:#0D2D52;margin:14px 0 4px}}
 select,button{{width:100%;padding:11px;font-size:15px;border:1px solid #ccc;border-radius:7px;box-sizing:border-box}}
 button{{margin-top:24px;background:#0D2D52;color:#fff;border:0;font-weight:700;cursor:pointer}}
 button:hover{{background:#16417a}} a.pdf{{display:block;text-align:center;margin-top:12px;color:#0D2D52;font-size:13px}}
 .ia{{margin:0 0 18px;padding:10px 12px;background:#F1F2F2;border-radius:8px;display:flex;
     align-items:center;gap:10px;font-size:12px;color:#333}}
 .ia .pastille{{width:10px;height:10px;border-radius:50%;background:#aaa;flex:none}}
 .ia .pastille.prete{{background:#16a34a}} .ia .pastille.demarrage{{background:#f59e0b;
     animation:pulse 1s infinite}} .ia .pastille.veille{{background:#9aa0a6}}
 .ia .pastille.injoignable,.ia .pastille.inconnu,.ia .pastille.desactivee{{background:#dc2626}}
 @keyframes pulse{{50%{{opacity:.35}}}}
 .ia .txt{{flex:1}} .ia .lib{{font-weight:700;color:#0D2D52}} .ia .det{{color:#777;font-size:11px}}
 .ia button{{width:auto;margin:0;padding:7px 12px;font-size:12px;border-radius:6px}}
 .ia button[disabled]{{background:#c9cdd2;cursor:default}}
</style></head><body>
<div class="carte">
 <h1>Portraits de territoires</h1>
 <p class="sub">Service prospective DPDP — choisir un territoire puis générer la fiche.</p>
 <div class="ia" id="ia">
   <span class="pastille" id="iaDot"></span>
   <span class="txt"><span class="lib" id="iaLib">IA : vérification…</span>
     <span class="det" id="iaDet"></span></span>
   <button id="iaBtn" onclick="startIA()" style="display:none">Démarrer l'IA</button>
 </div>
 <label>Niveau</label>
 <select id="niveau" onchange="maj()">{opts_niv}</select>
 <label>Territoire</label>
 <select id="code"></select>
 <button onclick="go()">Générer le portrait</button>
 <a class="pdf" href="#" id="lienpdf" onclick="dl();return false;">Télécharger en PDF</a>
</div>
<script>
 const DATA = {json.dumps(data, ensure_ascii=False)};
 function maj(){{
   const n=document.getElementById('niveau').value, s=document.getElementById('code');
   s.innerHTML=DATA[n].map(t=>`<option value="${{t.code}}">${{t.nom}} (${{t.code}})</option>`).join('');
 }}
 function go(){{const n=document.getElementById('niveau').value,c=document.getElementById('code').value;
   location.href=`/portrait?niveau=${{encodeURIComponent(n)}}&code=${{encodeURIComponent(c)}}`;}}
 function dl(){{const n=document.getElementById('niveau').value,c=document.getElementById('code').value;
   location.href=`/pdf?niveau=${{encodeURIComponent(n)}}&code=${{encodeURIComponent(c)}}`;}}
 maj();

 // --- Statut de l'IA souveraine (pastille + bouton Démarrer) ---
 const IA_LIB={{prete:"IA prête",demarrage:"IA en démarrage…",veille:"IA en veille",
   injoignable:"IA injoignable",inconnu:"IA : statut inconnu",desactivee:"IA non configurée"}};
 let iaTimer=null;
 function iaDet(s){{
   if(s.etat==='prete'&&s.billing_remaining_minutes!=null)
     return `modèle chargé · reste ~${{Math.round(s.billing_remaining_minutes)}} min avant veille`;
   if(s.etat==='demarrage') return 'réveil du GPU et chargement du modèle (jusqu\\'à quelques minutes)';
   if(s.etat==='veille') return 'le GPU est endormi ; la fiche sort avec le commentaire de repli';
   if(s.etat==='injoignable') return 'contrôleur GPU non joignable';
   return '';
 }}
 async function refreshIA(){{
   try{{
     const s=await (await fetch('/ia/status')).json();
     document.getElementById('iaDot').className='pastille '+s.etat;
     document.getElementById('iaLib').textContent=IA_LIB[s.etat]||('IA : '+s.etat);
     document.getElementById('iaDet').textContent=iaDet(s);
     const btn=document.getElementById('iaBtn');
     btn.style.display=(s.etat==='veille'||s.etat==='injoignable')?'inline-block':'none';
     btn.disabled=false; btn.textContent="Démarrer l'IA";
     // tant que ça démarre, on rafraîchit vite ; sinon, lentement.
     clearTimeout(iaTimer);
     iaTimer=setTimeout(refreshIA, s.etat==='demarrage'?5000:20000);
   }}catch(e){{ clearTimeout(iaTimer); iaTimer=setTimeout(refreshIA,20000); }}
 }}
 async function startIA(){{
   const btn=document.getElementById('iaBtn'); btn.disabled=true; btn.textContent='Démarrage…';
   try{{ await fetch('/warm',{{method:'POST'}}); }}catch(e){{}}
   setTimeout(refreshIA, 1500);
 }}
 refreshIA();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                return self._send(200, _page_accueil())
            if u.path == "/portrait":
                html = rendu.construire(q["niveau"][0], q["code"][0], mode="web")
                return self._send(200, html)
            if u.path == "/pdf":
                niveau, code = q["niveau"][0], q["code"][0]
                nom = referentiel.nom(niveau, code)
                html = rendu.construire(niveau, code, mode="pdf")
                out = config.SORTIE / f"Portrait_{niveau}_{code}.pdf"
                pdf.html_vers_pdf(html, out)
                data = out.read_bytes()
                fn = f"Portrait_{niveau}_{code}_{nom}.pdf".replace("/", "-").replace(" ", "_")
                return self._send(200, data, "application/pdf",
                                  {"Content-Disposition": f'attachment; filename="{fn}"'})
            if u.path.startswith("/carte/"):
                # /carte/<couche>/<code>.<ext>
                _, _, couche, fichier = u.path.split("/", 3)
                code, ext = fichier.rsplit(".", 1)
                p = cartes.chemin(couche, code, ext)
                if p is None:
                    return self._send(404, "carte absente", "text/plain")
                mime = "image/jpeg" if ext.lower() in ("jpg", "jpeg") else "image/png"
                return self._send(200, p.read_bytes(), mime, {"Cache-Control": "max-age=3600"})
            return self._send(404, "not found", "text/plain")
        except Exception as e:  # noqa: BLE001
            return self._send(500, f"Erreur : {_html.escape(str(e))}", "text/plain")

    def log_message(self, *a):  # silencieux
        pass


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Portraits de territoires : http://localhost:{PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
