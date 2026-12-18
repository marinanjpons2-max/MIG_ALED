"""Connexions entre les modules. Aucune simulation au moment de l'import."""
# Noms internes validés ; données de référence jamais modifiées en session.
utilisateur = [
    ['L', 'B', 'T_A', 'T_F', 'volume', 'lcb', 'T_vie', 't_util', 'h_tot', 'm_vol'],
    ['A_BT', 'h_B', 'A_T', 'C_stern', 'd_thruster', 'C_BTO', 'k_S'],
    ['cout_uni_pile', 'cout_uni_batterie', 'cout_uni_reservoir_H', 'cout_uni_reservoir_F',
     'cout_uni_moteur_elec', 'cout_uni_moteur_F', 'cout_fixe_moteur_elec', 'cout_fixe_moteur_F'],
]
UNITES_COUTS = {'cout_uni_pile': '€/kW', 'cout_uni_batterie': '€/kWh',
                'cout_uni_reservoir_H': '€/m³', 'cout_uni_reservoir_F': '€/m³',
                'cout_uni_reservoir_H_kwh': '€/kWh', 'cout_uni_reservoir_F_kwh': '€/kWh',
                'cout_uni_moteur_elec': '€/kW', 'cout_uni_moteur_F': '€/kW',
                'cout_fixe_moteur_elec': '€', 'cout_fixe_moteur_F': '€'}


def coef(Pmoy_H, Pmoy_F, T, to, Kwpile_Paul, t_piles, Kwhbatterie_Paul,
         kg_batterie, t_batteries, Kwmoteur_elec_Paul, Kwmoteur_F_Paul,
         kg_moteurelec, t_moteurelec, t_moteurF, kg_réservoir_H_Paul,
         kg_réservoir_F_Paul, m_vol, V_tot_Paul, coefficient_hydrogene=1.0):
    """Puissances chimiques en kW, capacités en kWh, masses en kg, durées en h.
    Coefficient hydrogene en kg, coefficient fioul en MJ.
    Attribution fractionnaire des composants. L'électricité à quai est hors ACV pour l'instant.
    """
    if min(t_piles, t_batteries, t_moteurelec, t_moteurF) <= 0:
        raise ValueError('Les durées de vie des composants doivent être positives.')
    if not 0 <= coefficient_hydrogene <= 1:
        raise ValueError('Le coefficient hydrogène doit appartenir à [0, 1].')
    hydrogene = coefficient_hydrogene * Pmoy_H*T*to/33.3
    fioul = Pmoy_F*T*to*3.6  # kWh chimiques -> MJ ; H2 reste en kg
    moteur = Kwmoteur_elec_Paul*kg_moteurelec*T*to/t_moteurelec
    reservoir = 8.7*kg_réservoir_H_Paul
    bateau = m_vol*V_tot_Paul/(7.5*10**6)
    fuel_cell = Kwpile_Paul*T*to/t_piles
    batterie = Kwhbatterie_Paul*kg_batterie*T*to/t_batteries
    coefficients_H = {'hydrogene': hydrogene, 'moteur': moteur, 'reservoir': reservoir,
                      'bateau': bateau, 'fuel_cell': fuel_cell, 'batterie': batterie}
    moteur = Kwmoteur_F_Paul*T*to/(206*t_moteurF)
    reservoir = 0.1*kg_réservoir_F_Paul
    coefficients_F = {'moteur': moteur, 'fioul': fioul, 'reservoir': reservoir, 'bateau': bateau}
    return coefficients_H, coefficients_F


def cout_abattement(couts_hydrogene, couts_fioul, tonne_co2_evitee):
    if tonne_co2_evitee <= 0:
        return None
    return (couts_hydrogene - couts_fioul)/tonne_co2_evitee

# Raccordement à main et à ACV après validation de la page 2 et réception de main.


def dimensionner_etude(navire, scenario):
    """Adaptateur explicite de la session vers main ; aucun défaut économique implicite."""
    from sorties import main
    from faisabilite_volumique import comparaison_propulsive, alertes_propulsives
    from copy import deepcopy
    if scenario.get('methode_hybride')=='MATLAB' and not scenario.get('configuration_matlab'):
        raise ValueError('Renseigner la configuration MATLAB dans le scénario énergie (page 2).')
    composants = scenario['composants']
    def masse(nom):
        return next(v for k,v in composants[nom].items() if k.startswith('Poids'))
    moteur = composants[scenario['choix_moteur_thermique']]
    eta_F = moteur['Rendement(en %)']/100
    dim = main(deepcopy(navire['geo']), deepcopy(navire['prop']), navire['t'], navire['v'],
                masse_spec_pile=masse(scenario['choix_pile']),
                masse_spec_batterie=masse(scenario['choix_batterie']),
                ratio_reservoir_H=masse('Réservoir H2 liquide'), ratio_reservoir_F=masse('Réservoir fioul'),
                rendement_fioul=eta_F, marge_secu=navire['marge_secu'],
                marge_batterie=navire['marge_batterie'], fenetre=navire['fenetre_lissage_s'], h_tot=navire['h_tot'],
                dynamique=scenario.get('configuration_matlab') if scenario.get('methode_hybride')=='MATLAB' else None)
    dim['comparaison_propulsive'] = comparaison_propulsive(scenario, dim)
    dim['avertissements'].extend(alertes_propulsives(dim['comparaison_propulsive']))
    return dim


def calculer_etude(navire, scenario, navir_H2):
    """Orchestration après dimensionnement convergé ; entrées de session inchangées."""
    if not navir_H2['convergence']:
        raise ValueError('Dimensionnement non convergé : ACV et économie interdites.')
    from interface import ACV, blocs_comparaison, NOMS_MIX_ACV
    from LCC import calculer_flux_etude
    from abattage import calcul_diesel, calcul_hydrogene
    d=navir_H2; c=scenario['composants']; bat=c[scenario['choix_batterie']]; pile=c[scenario['choix_pile']]
    me=c['Moteur électrique']; mf=c[scenario['choix_moteur_thermique']]
    def masse(r): return next(v for k,v in r.items() if k.startswith('Poids'))
    def vie(r): return r['Durée de vie(en h)']
    if scenario['part_mgo'] != 0:
        raise ValueError('part_mgo non nulle : modèle pilote absent pour PEMFC et ACV.')
    H,F=coef(d['Pmoy_H'],d['Pmoy_F'],navire['T_vie'],navire['t_util'],d['Kwpile_Paul'],vie(pile),d['Kwhbatterie_Paul'],masse(bat),vie(bat),d['Puissance moteur hydrogène [kW]'],d['Puissance moteur diesel [kW]'],masse(me),vie(me),vie(mf),d['kg_réservoir_H_Paul'],d['kg_réservoir_F_Paul'],navire['m_vol'],d['V_tot_Paul'],1.0) # consommation H2 déjà corrigée par le bilan de cycle
    # Coefficients des réservoirs : valeurs de référence 8,7 et 0,1, mais modifiables depuis la session.
    H['reservoir']=masse(c['Réservoir H2 liquide'])*d['kg_réservoir_H_Paul']
    F['reservoir']=masse(c['Réservoir fioul'])*d['kg_réservoir_F_Paul']
    taille=scenario['taille']; mix=scenario['scenario_acv']
    bh,bf=blocs_comparaison(taille,mix)
    nom="ACV comparée d'un {} bateau à hydrogène ou à fioul avec un mix électrique pour la production d'hydrogène {}".format('grand' if taille==1 else 'petit',NOMS_MIX_ACV[mix-1].lower())
    # Vérifier les coûts avant de générer un rapport sur disque.
    lccH=calculer_flux_etude(navire,scenario,d,'H'); lccF=calculer_flux_etude(navire,scenario,d,'F')
    taux=scenario['taux_actualisation']
    ch=calcul_hydrogene(lccH,taux); cf=calcul_diesel(lccF,taux)
    acv=ACV(H,bh,F,bf,nom)
    return {'acv':acv,'COEFFICIENTSH':H,'COEFFICIENTSF':F,'resultats_LCC':{'H':lccH,'F':lccF},'couts_hydrogene':ch['cout_total_actualise'],'couts_fioul':cf['cout_total_actualise'],'actualisation_H':ch,'actualisation_F':cf,'cout_abattement':cout_abattement(ch['cout_total_actualise'],cf['cout_total_actualise'],acv['tonne_co2_evitee'])}
