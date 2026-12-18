"""Comparaisons indicatives des appareils propulsifs et de la géométrie.

Les volumes de stockage sont les volumes minimaux de liquide, pas les
enveloppes extérieures des réservoirs. Aucun contrôle d'implantation/stabilité.
"""
SEUIL_MASSE = 2.
SEUIL_VOLUME = 3.


def bilan_equipements(scenario, dim):
    """Masses embarquées (kg) et volumes minimaux (m³), stocks avec marge.

    Les puissances et la capacité sont les valeurs installées (totales, y compris
    en MATLAB multi-chaînes). Les masses des moteurs sont ici comptabilisées,
    sans modifier la boucle hydrodynamique historique.
    """
    c = scenario['composants']

    def specifique(ligne, prefixe):
        return next(v for k, v in c[ligne].items() if k.startswith(prefixe))

    pf = dim['Puissance moteur diesel [kW]']
    ph = dim['Puissance moteur hydrogène [kW]']
    pp = dim['Kwpile_Paul']
    cb = dim['Kwhbatterie_Paul']
    sf = dim['kg_réservoir_F_Paul']
    sh = dim['kg_réservoir_H_Paul']
    moteur_f = scenario['choix_moteur_thermique']
    moteur_h = 'Moteur électrique'
    pile = scenario['choix_pile']
    batterie = scenario['choix_batterie']

    masses_f = dict(carburant=sf, reservoir=dim['masse_stockage_F_kg'],
                    moteur=pf*specifique(moteur_f, 'Poids'), pile=0., batterie=0.)
    masses_h = dict(carburant=sh, reservoir=dim['masse_stockage_H_kg'],
                    moteur=ph*specifique(moteur_h, 'Poids'),
                    pile=pp*specifique(pile, 'Poids'),
                    batterie=cb*specifique(batterie, 'Poids'))
    volumes_f = dict(stockage=sf/900.,
                     moteur=pf*specifique(moteur_f, 'Volume'), pile=0., batterie=0.)
    volumes_h = dict(stockage=sh/70.8,
                     moteur=ph*specifique(moteur_h, 'Volume'),
                     pile=pp*specifique(pile, 'Volume'),
                     batterie=cb*specifique(batterie, 'Volume'))
    return {'masses_F_kg': masses_f, 'masses_H_kg': masses_h,
            'volumes_F_m3': volumes_f, 'volumes_H_m3': volumes_h}


def comparaison_propulsive(scenario, dim):
    """Totaux et multiplicateurs H₂/fioul ; None si la référence est nulle."""
    b = bilan_equipements(scenario, dim)
    mf, mh = (sum(b[k].values()) for k in ('masses_F_kg', 'masses_H_kg'))
    vf, vh = (sum(b[k].values()) for k in ('volumes_F_m3', 'volumes_H_m3'))
    return dict(b, masse_F_kg=mf, masse_H_kg=mh, volume_F_m3=vf, volume_H_m3=vh,
                facteur_masse=mh/mf if mf > 0 else None,
                facteur_volume=vh/vf if vf > 0 else None)


def alertes_propulsives(comparaison):
    """Seuils indicatifs inclusifs; ne bloquent ni l'ACV ni le LCC."""
    alertes = []
    m, v = comparaison['facteur_masse'], comparaison['facteur_volume']
    if m is not None and m >= SEUIL_MASSE:
        alertes.append(f'Masse de l’appareil propulsif hydrogène : ×{m:.2f} par rapport au fioul (seuil ×{SEUIL_MASSE:g}).')
    if v is not None and v >= SEUIL_VOLUME:
        alertes.append(f'Volume minimal de l’appareil propulsif hydrogène : ×{v:.2f} par rapport au fioul (seuil ×{SEUIL_VOLUME:g}).')
    return alertes


def comparaison_volumes(navire, scenario, dim):
    b = bilan_equipements(scenario, dim)
    f_vol, h_vol = b['volumes_F_m3'], b['volumes_H_m3']
    g, f = dim['geo_H'], navire['geo']
    return [('Tirant arrière (m)', f['T_A'], g['T_A']),
            ('Tirant avant (m)', f['T_F'], g['T_F']),
            ('Tirant moyen (m)', (f['T_A']+f['T_F'])/2, (g['T_A']+g['T_F'])/2),
            ('Carène immergée (m³)', f['volume'], g['volume']),
            ('Volume total de coque — approximation (m³)', navire['v_tot'], dim['V_tot_Paul']),
            ('Volume de liquide stockable (m³)', f_vol['stockage'], h_vol['stockage']),
            ('Volume moteur (m³)', f_vol['moteur'], h_vol['moteur']),
            ('Volume pile (m³)', f_vol['pile'], h_vol['pile']),
            ('Volume batterie (m³)', f_vol['batterie'], h_vol['batterie']),
            ('Somme des volumes équipements — minimum (m³)', sum(f_vol.values()), sum(h_vol.values()))]
