"""Actualisation économique. Les coûts annuels H2 proviennent exclusivement de LCC."""
import pandas as pd

def calcul_diesel_ancien(puissance, heures, vie, capex_initial, taux, prix_diesel_annuels,
                 maintenance_h, vie_moteur, prix_moteur):
    # prix_moteur : coût d'achat total par remplacement, incluant la part fixe.
    # À construire avec LCC.cout_achat_composant lors du raccordement ;
    # capex_initial doit inclure le moteur initial une seule fois.
    energie = puissance * heures
    total_actualise = capex_initial
    energie_actualisee = 0.0
    opex_actualise = 0.0
    remplacements_actualises = 0.0
    lignes = []
    for an in range(1, vie + 1):
        prix = float(prix_diesel_annuels[an - 1])
        opex_energie = energie * prix
        opex_maintenance = heures * maintenance_h
        capex = 0.0
        heures_cumulees = an * heures
        heures_precedentes = (an - 1) * heures
        for duree, cout in [(vie_moteur, prix_moteur)]:
            if duree > 0:
                nb = int(heures_cumulees // duree) - int(heures_precedentes // duree)
                capex += nb * cout
        facteur = (1 + taux) ** an
        annuel = opex_energie + opex_maintenance + capex
        total_actualise += annuel / facteur
        energie_actualisee += energie / facteur
        opex_actualise += (opex_energie + opex_maintenance) / facteur
        remplacements_actualises += capex / facteur
        lignes.append({"Année": an, "Énergie diesel (€)": opex_energie,
                       "Maintenance (€)": opex_maintenance,
                       "Remplacements (€)": capex, "Total annuel (€)": annuel})
    cout_kwh = total_actualise / energie_actualisee if energie_actualisee else 0
    return {"cout_total_actualise": total_actualise, "cout_kwh": cout_kwh,
            "capex_initial": capex_initial, "remplacements_actualises": remplacements_actualises,
            "opex_actualise": opex_actualise, "table": pd.DataFrame(lignes),
            "energie_annuelle": energie}

def calcul_hydrogene(resultats_LCC, taux):
    """Actualise total_annuel : liste de coûts par année ou montant constant avec duree_vie.
    Les CAPEX déjà annualisés ne sont pas ajoutés une seconde fois.
    """
    from math import isfinite, ceil
    if 'flux' in resultats_LCC:
        return actualiser_flux(resultats_LCC, taux)
    vie = float(resultats_LCC['duree_vie'])
    if not isfinite(vie) or vie <= 0 or not isfinite(taux) or taux < 0:
        raise ValueError('Durée et taux invalides')
    n = ceil(vie)
    total = resultats_LCC['total_annuel']
    flux = [float(total)]*n if isinstance(total,(int,float)) else list(total)
    if len(flux) != n:
        raise ValueError('Un coût annuel est nécessaire pour chaque année de vie.')
    if not all(isfinite(float(c)) for c in flux):
        raise ValueError('Coûts non finis')
    # Dernière année proratisée si durée non entière.
    valeurs = [float(c)*min(1,vie-i)/(1+taux)**(i+min(1,vie-i)) for i,c in enumerate(flux)]
    return {'cout_total_actualise':sum(valeurs), 'flux_actualises':valeurs}


def actualiser_flux(resultats_LCC, taux):
    """Actualisation uniquement ; les coûts sont tous construits par LCC."""
    if taux < 0: raise ValueError('Taux négatif')
    flux=resultats_LCC['flux']
    pv_opex=sum((f['total_annuel']-f['remplacements'])/(1+taux)**f['temps'] for f in flux)
    pv_remp=sum(r['cout']/(1+taux)**r['temps'] for r in resultats_LCC['remplacements'])
    initial=resultats_LCC['capex_initial']
    return {'cout_total_actualise':initial+pv_remp+pv_opex,'capex_initial':initial,'remplacements_actualises':pv_remp,'opex_actualise':pv_opex}


def calcul_diesel(resultats_LCC, taux):
    return actualiser_flux(resultats_LCC,taux)
