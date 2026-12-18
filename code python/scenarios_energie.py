"""Trajectoires annuelles de CAPEX et prix électrique à partir des hypothèses V18.

Toutes les valeurs monétaires sont en euros constants ; les décotes décrivent
la valeur de marché des renouvelables, et non l'inflation ni le financement.
"""
import csv
import math
from parametres import DATA, CHOIX_CRE, parametre_production

AN_DEBUT, AN_FIN = 2027, 2050
TRAJECTOIRES_CAPEX = ('Pessimiste', 'Neutre', 'Optimiste')
SCENARIOS_DECOTE = ('Référence CRE', 'Faible (×0,5)', 'Forte (×1,5)', 'Sans décote', 'Personnalisée')
COUT_RESEAU_EUR_KWH = .005


def jalons_capex(choix='Neutre'):
    """Jalons du tableau du rapport : €/kW électrique installé."""
    if choix not in TRAJECTOIRES_CAPEX:
        raise ValueError('Trajectoire CAPEX inconnue.')
    return (parametre_production('capex_electrolyseur_kw'),
            parametre_production('capex_2050_'+choix.lower()))


def capex_annuel(an, initial, final):
    """Interpolation par taux composé constant, bornée à 2027–2050."""
    if not all(math.isfinite(x) and x >= 0 for x in (initial, final)):
        raise ValueError('CAPEX non négatifs et finis requis.')
    x = min(1., max(0., (an-AN_DEBUT)/(AN_FIN-AN_DEBUT)))
    if initial == 0 or final == 0:
        # Cas personnalisé avec un zéro : interpolation géométrique impossible.
        return initial + (final-initial)*x
    return initial*(final/initial)**x


def capex_scenario(scenario, an):
    """Ancien dictionnaire doté d'un seul CAPEX : coût constant (compatibilité)."""
    if 'capex_electrolyseur_kw' in scenario:
        initial = scenario['capex_electrolyseur_kw']
        final = scenario.get('capex_electrolyseur_2050_kw', initial)
    else:
        initial, final = jalons_capex(scenario.get('trajectoire_capex', 'Neutre'))
    return capex_annuel(an, initial, final)


def jalons_decote(choix='Référence CRE'):
    """Décotes de filière de V17, interpolées depuis 2025 (fractions)."""
    facteurs = dict(zip(SCENARIOS_DECOTE[:4], (1., .5, 1.5, 0.)))
    if choix not in facteurs:
        raise ValueError('Choix de décote inconnu ; donner les jalons personnalisés.')
    f = facteurs[choix]
    return {filiere: (min(1., f*parametre_production('decote_'+filiere+'_2025')),
                      min(1., f*parametre_production('decote_'+filiere+'_2050')))
            for filiere in ('photovoltaique','eolien')}


def decote_annuelle(an, debut, fin):
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in (debut, fin)):
        raise ValueError('Décotes attendues entre 0 et 100 %.')
    x = min(1., max(0., (an-2025)/25))
    return debut+(fin-debut)*x


def prix_hydro_reference(mix, marche='Central', coefficient_surplus=None, decotes=None):
    """Prix final €/kWh : spot + réseau (S1/2), ou surplus décoté + réseau (S3–5).
    decotes : dictionnaire filière -> (fraction 2025, fraction 2050).
    Le prix S3 est une moyenne 50/50 en énergie, pas en puissance.
    """
    if mix not in range(1,6) or marche not in CHOIX_CRE:
        raise ValueError('Mix ou hypothèse de marché inconnus.')
    if coefficient_surplus is None:
        coefficient_surplus = parametre_production('coefficient_surplus_prix')
    if not math.isfinite(coefficient_surplus) or not 0 <= coefficient_surplus <= 1:
        raise ValueError('Coefficient de surplus (prix) entre 0 et 1.')
    if decotes is None:
        decotes = jalons_decote()
    col = dict(zip(CHOIX_CRE,('spot_bas','spot_median','spot_haut')))[marche]
    with (DATA/'prix_elec_hydro_proposition.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    result = {}
    for row in rows:
        an, spot = int(row['annee']), float(row[col])
        if mix <= 2:
            prix = spot
        else:
            def filiere(n):
                return coefficient_surplus*(1-decote_annuelle(an,*decotes[n]))*spot
            prix = ((filiere('photovoltaique')+filiere('eolien'))/2 if mix == 3 else
                    filiere('photovoltaique' if mix == 4 else 'eolien'))
        result[an] = round(prix+COUT_RESEAU_EUR_KWH, 6)
    return result


def texte_serie(serie):
    return 'annee,prix\n'+'\n'.join(f'{a},{v:.6f}' for a,v in sorted(serie.items()))
