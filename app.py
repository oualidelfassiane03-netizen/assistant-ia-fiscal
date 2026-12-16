import json, re
import streamlit as st
from rank_bm25 import BM25Okapi
from openai import OpenAI

st.set_page_config(page_title="Assistant IA Fiscal", page_icon="⚖️", layout="wide")

# Récupération automatique de la clé API cachée (Secrets)
api_key = st.secrets.get("OPENROUTER_API_KEY", "")

# Barre latérale (exactement comme l'autre groupe)
with st.sidebar:
    st.title("⚖️ Assistant IA Fiscal")
    st.write("Réponses fondées sur les textes officiels fournis (CGI, Lois de Finances, Notes circulaires DGI...). Chaque règle est suivie de sa référence.")
    
    if api_key:
        st.success("Prêt : clé API configurée.")
    else:
        api_key = st.text_input("Clé API OpenRouter (sk-or-v1-...)", type="password")

    modele = st.radio(
        "Modèle",
        ["Gratuit (OpenRouter Auto)", "Claude Opus (payant, meilleure qualité)"]
    )
    modele_id = "openrouter/free" if "Gratuit" in modele else "anthropic/claude-opus-4"

    if st.button("Nouvelle conversation"):
        st.session_state.messages = []
        st.rerun()

    st.caption("Information générale, pas un conseil fiscal ou juridique.")

# Chargement de la base de données
@st.cache_resource
def charger_base():
    with open("base_fiscale.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    corpus = [re.findall(r'\w+', d["texte"].lower()) for d in data]
    bm25 = BM25Okapi(corpus)
    return data, bm25

try:
    data, bm25 = charger_base()
except Exception:
    st.error("Base introuvable. Lance d'abord 'py preparer.py'.")
    st.stop()

def rechercher_articles(question, n=6):
    q = question.lower()
    q = q.replace("is", "impôt sur les sociétés is").replace("ir", "impôt sur le revenu ir").replace("tva", "taxe sur la valeur ajoutée tva")
    mots = re.findall(r'\w+', q)
    scores = bm25.get_scores(mots)
    meilleurs_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:n]
    return [data[i] for i in meilleurs_indices if scores[i] > 0]

if "messages" not in st.session_state:
    st.session_state.messages = []

st.caption("Posez une question de fiscalité ou de droit des affaires marocain. Chaque réponse cite ses sources.")

# Boutons d'exemples en un clic (comme sur la capture)
question_choisie = None
if len(st.session_state.messages) == 0:
    st.markdown("**Exemples :**")
    exemples = [
        "Quel est le taux de l'IS pour une société dont le bénéfice net est de 2 millions de dirhams ?",
        "Quels sont les taux de TVA applicables au Maroc ?",
        "Pendant combien d'années un déficit fiscal peut-il être reporté ?",
        "Quel est le taux de déduction des frais professionnels pour un salarié ?"
    ]
    for ex in exemples:
        if st.button(ex):
            question_choisie = ex

# Affichage des anciens messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Saisie manuelle ou clic sur un exemple
question_saisie = st.chat_input("Votre question...")
question = question_choisie or question_saisie

if question:
    if not api_key:
        st.warning("⚠️ Clé API non configurée.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Recherche dans les textes officiels..."):
            extraits_trouves = rechercher_articles(question, n=6)
            
            with st.expander("🔍 Consultations de la base (articles trouvés)"):
                for ext in extraits_trouves:
                    st.markdown(f"**{ext['source']}**")
                    st.caption(ext["texte"][:400] + "...")

            contexte = "\n\n---\n\n".join([f"SOURCE : {e['source']}\nTEXTE :\n{e['texte']}" for e in extraits_trouves])

            prompt_systeme = """Tu es un expert en fiscalité marocaine.
Règles strictes :
1. Réponds en français, UNIQUEMENT à partir des extraits officiels fournis ci-dessous, jamais de mémoire.
2. Indique après chaque règle la référence exacte entre parenthèses, par exemple (CGI 2025, Art. 19).
3. Termine toujours ta réponse par une section 'Références :' listant les articles utilisés.
4. Si les extraits fournis ne permettent pas de répondre, dis-le clairement et n'invente rien."""

            client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
            try:
                reponse = client.chat.completions.create(
                    model=modele_id,
                    messages=[
                        {"role": "system", "content": prompt_systeme},
                        {"role": "user", "content": f"EXTRAITS OFFICIELS :\n{contexte}\n\nQUESTION :\n{question}"}
                    ],
                    temperature=0.1
                )
                texte_reponse = reponse.choices[0].message.content
                st.markdown(texte_reponse)
                st.session_state.messages.append({"role": "assistant", "content": texte_reponse})
            except Exception as err:
                st.error(f"Erreur : {err}")