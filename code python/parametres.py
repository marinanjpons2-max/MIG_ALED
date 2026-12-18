"""Lecture et validation des références, sans dépendance Streamlit."""
import csv
import io
import math
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DATA = RACINE / 'data'
VITESSES = RACINE / 'Vitesses'
COL_PRIX_BAT_PILE = 'Prix batterie (€/kWh) ou pile (€/kW)'
COL_PRIX_MOTEUR = 'Prix moteur (€/kW)'
COL_PRIX_FIXE_MOTEUR = 'Prix fixe moteur (€)'
COL_PRIX_VOLUME = 'Prix réservoir ou coque (€/m³)' 

# Identifiants persistants pour les colonnes CSV et les noms de profils.
NOMS_NAVIRE = {'gros_porte_conteneur_apl_vanda': 'Gros porte-conteneur (APL VANDA)', 'cruise_ferry_stavangerfjord': 'Cruise Ferry (STAVANGERFJORD)', 'tanker_lng': 'Tanker LNG', 'petit_cargo_ship': 'Petit cargo ship', 'ferry_navette': 'Ferry navette', 'chalutier_hauturier_16_30_m': 'Chalutier hauturier (16 à 30 m)', 'barge_fluviale': 'Barge fluviale', 'yacht_vedette_rapide_moins_24_m': 'Yacht / Vedette rapide (< 24 m)', 'megayacht_plus_60_m': 'Mégayacht > 60 m'}
ANCIENS_NOMS_NAVIRE = {'Gros porte-conteneur (type APL VANDA)': 'gros_porte_conteneur_apl_vanda', 'Cruise Ferry (STAVANGERFJORD)(comme ferry marsille corse en gros)': 'cruise_ferry_stavangerfjord', 'CHEMICAL/OIL TANKER': 'chemical_oil_tanker', 'PETIIT CARGO SHIP': 'petit_cargo_ship', 'Ferry navette': 'ferry_navette', 'Chalutiers hauturiers (16 à 30m)': 'chalutier_hauturier_16_30_m', 'Barge fluviale': 'barge_fluviale', 'Ferry moyen': 'ferry_moyen', 'vraquier (liquide et solide)': 'vraquier', 'Yacht / Vedette rapide (< 24 m)': 'yacht_vedette_rapide_moins_24_m', 'Mégayacht > 60 m': 'megayacht_plus_60_m'}


def nombre(valeur):
    s = str(valeur).strip().replace(' ', '').replace('\u202f', '').replace('\xa0', '').replace(',', '.')
    if not s:
        return None
    n = float(s)
    if not math.isfinite(n):
        raise ValueError('Valeur non finie')
    return n


def lire_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))


def references_navires():
    lignes = lire_csv(DATA / 'donnees_reference.csv')
    noms = [ANCIENS_NOMS_NAVIRE.get(n, n) for n in lignes[0][1:]]
    noms = ['megayacht_plus_60_m' if n == 'megayatch_plus_60_m' else n for n in noms]
    if len(set(noms)) != len(noms):
        raise ValueError('Identifiants de navires dupliqués.')
    resultats = {nom: {} for nom in noms}
    for ligne in lignes[1:]:
        if not ligne or not ligne[0]:
            continue
        cle = {'T_B':'T_F', 'i_e':'i_E', 'h_tote':'h_tot'}.get(ligne[0], ligne[0])
        if cle in ('courbe vitesse', 'marge_sécu'):
            continue
        for i, nom in enumerate(noms, 1):
            resultats[nom][cle] = nombre(ligne[i]) if i < len(ligne) else None
    # L'ancien tanker ne constitue pas une référence géométrique pour le LNG.
    resultats.pop('vraquier', None)
    if 'chemical_oil_tanker' in resultats:
        ancien = resultats.pop('chemical_oil_tanker')
        if 'tanker_lng' not in resultats:
            resultats['tanker_lng'] = {k: None for k in ancien}
    return resultats


def references_scenarios():
    lignes = lire_csv(DATA / 'donnees_scenarios.csv')
    return {r[0]: dict(zip(lignes[0][1:], r[1:])) for r in lignes[1:] if r and r[0]}


def volume_total(L, B, volume, h_tot, T_A, T_F):
    if any(x is None for x in (L, B, volume, h_tot, T_A, T_F)):
        return None
    tm = (T_A+T_F)/2
    if min(L,B,volume,T_A,T_F) <= 0 or h_tot < tm:
        raise ValueError('Dimensions non physiques : la hauteur totale doit être au moins égale au tirant d’eau moyen.')
    return volume + L*B*(h_tot-tm)


def profil_reference(nom):
    dossier = RACINE / 'profil_vitesse_reference'
    if nom in NOMS_NAVIRE:
        p = dossier / (nom + '.csv')
        if p.is_file():
            return p
    return None


def lire_profil(texte, diagnostics=None, fusion_doublons=True):
    """Lit les trois en-têtes admis ; les données originales restent intactes."""
    lecteur = csv.DictReader(io.StringIO(texte.lstrip('\ufeff')))
    formats = {('t', 'v'), ('temps_s', 'SOG_m_s'), ('temps_ecoule_s', 'SOG_m_s')}
    if tuple(lecteur.fieldnames or []) not in formats:
        raise ValueError('En-têtes admis : t,v ; temps_s,SOG_m_s ; temps_ecoule_s,SOG_m_s (s, m/s).')
    ct, cv = lecteur.fieldnames
    t, groupes = [], []
    doublons = 0
    for r in lecteur:
        ti, vi = nombre(r[ct]), nombre(r[cv])
        if ti is None or vi is None or ti < 0 or vi < 0 or (t and ti < t[-1]):
            raise ValueError('Temps croissants et vitesses positives ou nulles requis.')
        if t and ti == t[-1]:
            if not fusion_doublons:
                raise ValueError('Horodatages dupliqués : activer explicitement leur fusion par moyenne.')
            groupes[-1].append(vi)
            doublons += 1
        else:
            t.append(ti)
            groupes.append([vi])
    v = [sum(g)/len(g) for g in groupes]
    if len(t) < 2 or not any(v):
        raise ValueError('Au moins deux points et une vitesse non nulle sont nécessaires.')
    from statistics import median
    dt = [b-a for a,b in zip(t,t[1:])]
    med = median(dt)
    if diagnostics is not None:
        diagnostics.update(doublons=doublons,
                           groupes_divergents=sum(len(set(g))>1 for g in groupes),
                           pas_min=min(dt), pas_median=med, pas_max=max(dt),
                           interruptions=sum(d>10*med for d in dt))
    return t, v


def lire_prix(texte):
    lecteur = csv.DictReader(io.StringIO(texte.lstrip('\ufeff')))
    if lecteur.fieldnames != ['annee','prix']:
        raise ValueError('En-têtes attendus : annee,prix')
    result = {}
    for r in lecteur:
        an, prix = nombre(r['annee']), nombre(r['prix'])
        if an is None or int(an) != an or prix is None or prix < 0 or int(an) in result:
            raise ValueError('Années entières distinctes et prix non négatifs requis.')
        result[int(an)] = prix
    if not result or sorted(result) != list(range(min(result), max(result)+1)):
        raise ValueError('La série doit contenir toutes les années entre son début et sa fin.')
    return result


HEURES_ELECTROLYSE = {i:nombre(next(iter(references_scenarios()['heures_electrolyse_scenario'+str(i)].values()))) for i in (1,2)}
CHOIX_CRE = ('Bas', 'Central', 'Haut')
PRIX_CRE_DEFAUT = {1:'Haut', 2:'Central', 3:'Central', 4:'Central', 5:'Central'}
# Production nominale renouvelable et part de son énergie réellement accessible en surplus.
# Hypothèses exploratoires, pas une simulation horaire.
def parametre_production(cle):
    return nombre(next(iter(references_scenarios()[cle].values())))


def facteur_charge_production(mix, cf_photovoltaique=None, cf_eolien=None,
                              part_surplus_photovoltaique=None, part_surplus_eolien=None):
    if mix in (1, 2):
        return HEURES_ELECTROLYSE[mix]/8760
    if mix not in (3, 4, 5):
        raise ValueError('Mix ACV invalide.')
    def effectif(cf, part, filiere):
        if cf is None: cf = parametre_production('cf_'+filiere)
        if part is None: part = parametre_production('part_surplus_'+filiere)
        if not all(math.isfinite(x) and 0 < x <= 1 for x in (cf, part)):
            raise ValueError('Facteur de charge et part de surplus : strictement positifs, au plus 100 %.')
        return cf*part
    pv = effectif(cf_photovoltaique, part_surplus_photovoltaique, 'photovoltaique') if mix in (3,4) else None
    vent = effectif(cf_eolien, part_surplus_eolien, 'eolien') if mix in (3,5) else None
    # Puissance nominale de l’électrolyseur = somme des puissances EnR de référence.
    # Dans S3, chacune fournit 50 % de l’énergie captée (non 50 % de la puissance).
    return 2/(1/pv+1/vent) if mix==3 else pv if mix==4 else vent


def lire_prix_electrique(texte):
    """Points annuels en €/kWh ; interpolation linéaire entre années saisies."""
    lecteur = csv.DictReader(io.StringIO(texte.lstrip('\ufeff')))
    if lecteur.fieldnames != ['annee','prix']:
        raise ValueError('En-têtes attendus : annee,prix')
    points = {}
    for r in lecteur:
        an, p = nombre(r['annee']), nombre(r['prix'])
        if an is None or int(an)!=an or p is None or p<0 or int(an) in points or not 1900<=an<=2500:
            raise ValueError('Années distinctes (1900–2500) et prix finis non négatifs requis.')
        points[int(an)] = p
    if not points: raise ValueError('Saisir au moins un point de prix.')
    annees = sorted(points)
    result = dict(points)
    for a,b in zip(annees,annees[1:]):
        for y in range(a+1,b):
            result[y] = points[a]+(points[b]-points[a])*(y-a)/(b-a)
    return dict(sorted(result.items()))


def prix_annuel(series, an, fin_reference=None):
    """Prolonge le dernier point ; une série personnalisée peut aller au-delà de 2050."""
    if not series: raise ValueError('Série de prix vide.')
    a=min(an,max(series)) if fin_reference is None else min(an,fin_reference)
    if a not in series: raise ValueError('Prix absent pour l’année {}'.format(a))
    return series[a]

def prix_reference(fichier, choix, gros=False, mix=2):
    lignes = lire_csv(DATA / fichier)
    colonne = choix + (' >=5000GT (€/MWh)' if gros else ' <5000GT (€/MWh)') if fichier == 'prix_mgo.csv' else choix + ' (€/kWh)'
    if fichier == 'prix_elec_hydro.csv':
        # Compatibilité anciens appels de test ; la page 2 utilise les libellés CRE explicites.
        choix = {'Optimiste':'Bas', 'Neutre':'Central', 'Pessimiste':'Haut'}.get(choix,choix)
        if mix not in range(1,6) or choix not in CHOIX_CRE:
            raise ValueError('Mix ou hypothèse de prix CRE invalide.')
        colonne = 'S{} - {} (€/kWh)'.format(mix,choix)
    i = lignes[0].index(colonne)
    return 'annee,prix\n' + '\n'.join(r[0]+','+r[i] for r in lignes[1:] if r)
