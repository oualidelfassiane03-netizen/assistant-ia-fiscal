import os, re, json
import fitz  # PyMuPDF

DOSSIER_PDF = "pdfs"
FICHIER_BASE = "base_fiscale.json"

extraits = []

if not os.path.exists(DOSSIER_PDF):
    print("Erreur : Le dossier 'pdfs' n'existe pas !")
    exit()

fichiers = [f for f in os.listdir(DOSSIER_PDF) if f.lower().endswith(".pdf")]
print(f"Lecture de {len(fichiers)} fichier(s) PDF en cours...")

for nom_fichier in fichiers:
    chemin = os.path.join(DOSSIER_PDF, nom_fichier)
    doc = fitz.open(chemin)
    nom_court = nom_fichier.replace(".pdf", "").replace(".PDF", "")
    
    texte_complet = ""
    for num_page, page in enumerate(doc, start=1):
        texte_complet += f"\n[PAGE {num_page}]\n" + page.get_text("text")
    
    # Découpage par Article (ex: Article 19, Article 247 bis...)
    morceaux = re.split(r'(?=\n\s*Article\s+\d+)', texte_complet)
    
    if len(morceaux) > 3:
        for morceau in morceaux:
            morceau = morceau.strip()
            if len(morceau) < 50:
                continue
            match_art = re.match(r'Article\s+([^\n\.\-:]+)', morceau)
            ref_art = f"Art. {match_art.group(1).strip()}" if match_art else "Extrait"
            match_page = re.search(r'\[PAGE (\d+)\]', morceau)
            page_info = f", p. {match_page.group(1)}" if match_page else ""
            texte_propre = re.sub(r'\[PAGE \d+\]\n?', '', morceau)
            
            extraits.append({
                "source": f"{nom_court} ({ref_art}{page_info})",
                "texte": texte_propre[:4000]
            })
    else:
        # Si ce n'est pas un code avec des "Article X" (ex: note circulaire), découpage par page
        for num_page, page in enumerate(doc, start=1):
            t = page.get_text("text").strip()
            if len(t) > 50:
                extraits.append({
                    "source": f"{nom_court} (Page {num_page})",
                    "texte": t[:4000]
                })

with open(FICHIER_BASE, "w", encoding="utf-8") as f:
    json.dump(extraits, f, ensure_ascii=False, indent=2)

print(f"TERMINÉ ! {len(extraits)} extraits citables ont été enregistrés dans '{FICHIER_BASE}'.")