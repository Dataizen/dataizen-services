"""Point d'entrée en ligne de commande.

Exemples :
    python -m portraits EPCI 200069052            # HTML dans out/
    python -m portraits EPCI 200069052 --pdf       # HTML + PDF
    python -m portraits EPCI "CA Grand Belfort"     # par nom
"""
import argparse
import sys

from . import config, rendu, pdf, referentiel


def main(argv=None):
    ap = argparse.ArgumentParser(prog="portraits", description="Portrait de territoire (phase 1)")
    ap.add_argument("niveau", choices=config.NIVEAUX)
    ap.add_argument("territoire", help="code (ex. 200069052) ou nom exact (ex. 'CA Grand Belfort')")
    ap.add_argument("--pdf", action="store_true", help="exporter aussi en PDF")
    args = ap.parse_args(argv)

    code = args.territoire
    if not any(str(it["code"]).strip() == code.strip() for it in referentiel.liste(args.niveau)):
        trouve = referentiel.code_depuis_nom(args.niveau, args.territoire)
        if trouve is None:
            print(f"Territoire introuvable au niveau {args.niveau} : {args.territoire}", file=sys.stderr)
            return 2
        code = trouve

    nom = referentiel.nom(args.niveau, code)
    html = rendu.construire(args.niveau, code, mode="pdf")  # file:// : HTML local autonome
    base = f"Portrait_{args.niveau}_{code}_{nom}".replace("/", "-").replace(" ", "_")
    chemin_html = config.SORTIE / f"{base}.html"
    chemin_html.parent.mkdir(parents=True, exist_ok=True)
    chemin_html.write_text(html, encoding="utf-8")
    print(f"HTML : {chemin_html}")

    if args.pdf:
        chemin_pdf = pdf.html_vers_pdf(html, config.SORTIE / f"{base}.pdf")
        print(f"PDF  : {chemin_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
