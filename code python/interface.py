import json
import pandas as pd
import re
import plotly.graph_objects as go
from pathlib import Path




CHEMIN_RESULTATS = Path(__file__).resolve().parent.parent / "data" / "resultats_acv.json"


with open(CHEMIN_RESULTATS, "r", encoding="utf-8") as fichier:
       BLOCS = json.load(fichier)


BLOCSHG1 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario1"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesg"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}


BLOCSFG = {
   "fioul": BLOCS["impacts_autres_blocs"]["fioulg"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurst"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirst"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}


BLOCSHG2 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario2"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesg"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}




BLOCSHG3 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario3"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesg"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}




BLOCSHP1 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario1"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesp"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}


BLOCSFP = {
   "fioul": BLOCS["impacts_autres_blocs"]["fioulp"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurst"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirst"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}


BLOCSHP2 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario2"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesp"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"]
}




BLOCSHP3 = {
   "hydrogene": BLOCS["impacts_hydrogene"]["scenario3"],
   "fuel_cell": BLOCS["impacts_autres_blocs"]["fuel_cell"],
   "batterie": BLOCS["impacts_autres_blocs"]["batteriesp"],
   "moteur": BLOCS["impacts_autres_blocs"]["moteurse"],
   "reservoir": BLOCS["impacts_autres_blocs"]["reservoirse"],
   "bateau": BLOCS["impacts_autres_blocs"]["bateaux"],
}




# Nouveaux mixes : mêmes blocs d'équipement, seul le bloc H2 varie.
BLOCSHG4 = dict(BLOCSHG1, hydrogene=BLOCS["impacts_hydrogene"]["scenario4"])
BLOCSHG5 = dict(BLOCSHG1, hydrogene=BLOCS["impacts_hydrogene"]["scenario5"])
BLOCSHP4 = dict(BLOCSHP1, hydrogene=BLOCS["impacts_hydrogene"]["scenario4"])
BLOCSHP5 = dict(BLOCSHP1, hydrogene=BLOCS["impacts_hydrogene"]["scenario5"])
NOMS_MIX_ACV = ('1 — Décarbonation pessimiste', '2 — Décarbonation optimiste (N1)', '3 — 50 % photovoltaïque / 50 % éolien', '4 — 100 % photovoltaïque', '5 — 100 % éolien')


def blocs_comparaison(taille, mix):
    if taille not in (1, 2) or mix not in range(1, 6):
        raise ValueError('Taille ou mix ACV invalide.')
    return ({1: (BLOCSHG1,BLOCSHG2,BLOCSHG3,BLOCSHG4,BLOCSHG5),
             2: (BLOCSHP1,BLOCSHP2,BLOCSHP3,BLOCSHP4,BLOCSHP5)}[taille][mix-1],
            {1:BLOCSFG, 2:BLOCSFP}[taille])


   # LECTURE DES RESULTATS ACV
def ACV(COEFFICIENTS1,BLOCS1,COEFFICIENTS2, BLOCS2, nom_comparaison, identifiant=None) :


   DOSSIER_RESULTATS = Path(__file__).resolve().parent.parent / "Results"
   DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)


   # FONCTION DE SOMME DES IMPACTS


   def sommer_impacts(blocs, coefficients):


       impacts_totaux = {}


       for nom_bloc, impacts in blocs.items():


           coefficient = coefficients[nom_bloc]


           for categorie, donnees in impacts.items():


               valeur = donnees["valeur"]
               unite = donnees["unite"]


               if categorie not in impacts_totaux:


                   impacts_totaux[categorie] = {
                       "valeur": 0,
                       "unite": unite
                   }


               elif impacts_totaux[categorie]["unite"] != unite:


                   raise ValueError(
                       f"Unités incompatibles pour {categorie}"
                   )


               impacts_totaux[categorie]["valeur"] += valeur * coefficient


       return impacts_totaux




   # AFFICHAGE DES RESULTATS


   def generer_rapport(impacts_compares, impacts_ref, nom_comparaison):
       """Génère un rapport HTML comparant les impacts hydrogène et fioul."""
       categories = sorted(set(impacts_compares) | set(impacts_ref))
       lignes = []


       for categorie in categories:
           h = impacts_compares.get(categorie)
           f = impacts_ref.get(categorie)


           valeur_h = h["valeur"] if h is not None else None
           valeur_f = f["valeur"] if f is not None else None
           unite = h["unite"] if h is not None else f["unite"]


           relatif = (
               valeur_h / valeur_f * 100
               if valeur_h is not None and valeur_f not in (None, 0)
               else None
           )


           lignes.append({
               "Catégorie d'impact": categorie,
               "Unité": unite,
               "Hydrogène": valeur_h,
               "Fioul": valeur_f,
               "Hydrogène / Fioul (%)": relatif,
           })


       df = pd.DataFrame(lignes)


       fig = go.Figure()
       fig.add_trace(go.Bar(
           name="Fioul (référence = 100 %)",
           x=df["Catégorie d'impact"],
           y=[100 if pd.notna(v) and v != 0 else None for v in df["Fioul"]],
       ))
       fig.add_trace(go.Bar(
           name="Hydrogène",
           x=df["Catégorie d'impact"],
           y=df["Hydrogène / Fioul (%)"],
       ))
       fig.update_traces(marker_line_width=0)
       fig.data[0].marker.color='#123B70'
       fig.data[1].marker.color='#0086AF'
       fig.update_layout(
           title=f"Impacts relatifs - {nom_comparaison}",
           xaxis_title="Catégories d'impact",
           yaxis_title="Impact relatif (%)",
           barmode="group",
           template="plotly_white",
       )


       # Les unités varient par catégorie : graphiques absolus séparés.
       from plotly.subplots import make_subplots
       import math
       absolu = make_subplots(rows=math.ceil(len(df)/2), cols=2, subplot_titles=df["Catégorie d'impact"].tolist())
       for i, ligne in df.iterrows():
           absolu.add_trace(go.Bar(x=['Hydrogène','Fioul'],y=[ligne['Hydrogène'],ligne['Fioul']],marker_color=['#0086AF','#123B70'],showlegend=False),row=i//2+1,col=i%2+1)
           absolu.update_yaxes(title_text=ligne['Unité'],row=i//2+1,col=i%2+1)
       absolu.update_layout(height=280*math.ceil(len(df)/2),template='plotly_white',title='Impacts absolus')
       graphique_absolu=absolu.to_html(full_html=False,include_plotlyjs=False)
       tableau = df.to_html(
           index=False,
           border=0,
           float_format=lambda x: f"{x:.6g}",
       )
       graphique = fig.to_html(full_html=False, include_plotlyjs=True)


       html = f"""<!DOCTYPE html>
   <html lang="fr">
   <head>
   <meta charset="utf-8">
   <title>Rapport ACV - {nom_comparaison}</title>
   <style>
   body {{ font-family: Arial, sans-serif; margin: 35px; }}
   table {{ border-collapse: collapse; width: 100%; }}
   th, td {{ border: 1px solid #ddd; padding: 9px; text-align: center; }}
   th {{ background: #eeeeee; }}
   </style>
   </head>
   <body>
   <h1>Rapport ACV - {nom_comparaison}</h1>
   <h2>Impacts relatifs</h2>
   <p>Le fioul constitue la référence (100 %).</p>
   {graphique}
   <h2>Valeurs absolues par catégorie</h2>
   {graphique_absolu}
   {tableau}
   </body>
   </html>
   """
       nom_fichier = re.sub(r"[^A-Za-z0-9_-]+", "_", nom_comparaison).strip("_")
       suffixe = identifiant or __import__("uuid").uuid4().hex
       chemin = DOSSIER_RESULTATS / f"rapport_{nom_fichier}_{suffixe}.html"
       chemin.write_text(html, encoding="utf-8")
       print(f"Rapport créé : {chemin}")
       return chemin


# CALCUL DES IMPACTS TOTAUX
   impacts_compares = sommer_impacts(BLOCS1, COEFFICIENTS1)
   impacts_ref = sommer_impacts(BLOCS2, COEFFICIENTS2)


   chemin = generer_rapport(impacts_compares, impacts_ref, f"{nom_comparaison}")


   if impacts_ref['Climate change']['unite'] != 'kg CO2 eq' or impacts_compares['Climate change']['unite'] != 'kg CO2 eq':
       raise ValueError('Unité climat inattendue')
   return {'impacts_H':impacts_compares,'impacts_F':impacts_ref,'tonne_co2_evitee':(impacts_ref['Climate change']['valeur']-impacts_compares['Climate change']['valeur'])/1000,'rapport':str(chemin),'nom_comparaison':nom_comparaison}



