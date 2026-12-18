"""Page 1 de l'interface générale. Lancer avec Streamlit."""
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="MIG ALEF | Comparaison des propulsions maritimes",layout="wide")
st.markdown("""<style>h1,h2,h3 {color:#123B70;} [data-testid=stSidebar] {border-right:3px solid #0086AF;} .mig-banner {border-bottom:3px solid #0086AF;color:#123B70;font-weight:700;letter-spacing:.04em;padding:0.6rem 0;margin-bottom:1rem;} </style><div class='mig-banner'>MINES PARIS – PSL · MIG ALEF | Étude de propulsion maritime</div>""",unsafe_allow_html=True)

# ============================================================
# TEXTE DE PRESENTATION : remplacer le contenu entre triples guillemets.
# ============================================================
TEXTE_PRESENTATION = """
Cette interface permet d'étudier un navire de référence ou un navire personnalisé
et de comparer deux configurations : la propulsion au fioul et la propulsion
hybride associant des piles à combustible hydrogène et des batteries.

La comparaison porte sur le dimensionnement technique, les impacts environnementaux
sur le cycle de vie, les coûts économiques et le coût d'abattement du CO₂.
"""

from page_parametres import afficher

page = st.sidebar.radio("Navigation", ["1. Présentation", "2. Paramétrage", "3. Résultats", "4. Simulation PAC-batterie"])
if page == "1. Présentation":
    st.title("Comparaison des systèmes de propulsion maritime")
    st.markdown(TEXTE_PRESENTATION)
    
    guide = Path(__file__).resolve().parent.parent / 'MODE_D_EMPLOI.md'
    st.download_button('Télécharger le mode d’emploi', guide.read_text(encoding='utf-8'), file_name=guide.name, mime='text/markdown')
    architecture = guide.with_name('ARCHITECTURE_CODE.md')
    st.download_button('Télécharger le guide d’architecture du code', architecture.read_text(encoding='utf-8'), file_name=architecture.name, mime='text/markdown')

elif page == "2. Paramétrage":
    afficher()
elif page == "3. Résultats":
    from page_resultats import afficher_resultats
    afficher_resultats()

else:
    from page_dynamique import afficher_dynamique
    afficher_dynamique()
