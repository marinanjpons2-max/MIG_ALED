"""Boucle masse → tirant d'eau → puissance, à partir de la carène fioul initiale.
Les masses spécifiques et marges proviennent de l'étude, pas de constantes locales.
"""
import numpy as np
from scipy.integrate import trapezoid
from chaine_puissance import puissance_tot_tab, puissance_moteur_diesel_tab
from dimensionnement_pile import p_moyg
from dimensionnement_batterie import batterie
from ratio_pile_batterie import ratio_pile_batterie
from faisabilite_masse_tirant import nouvelle_geometrie


def dimensionner_hydrogene(geo, prop, t, v, fenetre, marge_batterie, dynamique=None):
    if dynamique is not None:
        from dynamique_pac.raccord import bilan_navire
        p_arbre = np.asarray(puissance_moteur_diesel_tab(geo, prop, v))
        return bilan_navire(t, p_arbre, dynamique)
    p_tot = puissance_tot_tab(geo, prop, v)
    p_pile = p_moyg(t, p_tot, fenetre=fenetre)
    if not np.all(np.isfinite(p_tot)) or np.any(p_tot < 0) or max(p_pile) <= 0:
        raise ValueError('Puissance électrique invalide ou nulle.')
    p_bat = p_tot - p_pile
    # Convention validée : E_u avec marge modifiable, et non E_nom.
    e_bat_wh = batterie(t, p_bat, E_res=0)['E_u'] * (1+marge_batterie)
    bilan = ratio_pile_batterie(t, p_tot, p_pile, max(p_pile)/1000, e_bat_wh/1000)
    masse_h = bilan['masse_H2_kg']
    p_arbre = np.asarray(puissance_moteur_diesel_tab(geo, prop, v))
    return dict(p_tot=p_tot, p_pile=p_pile, p_arbre=p_arbre,
                batterie_wh=float(e_bat_wh), masse_h=float(masse_h),
                energie_pile_j=bilan['energie_pile_kwh']*3.6e6, bilan_pile_batterie=bilan)


def masse_composants_hydrogene(dim, masse_spec_pile, masse_spec_batterie,
                               ratio_reservoir_H, marge_secu):
    stock = dim['masse_h']*(1+marge_secu)
    return (stock*(1+ratio_reservoir_H)
            + masse_spec_batterie*dim['batterie_wh']/1000
            + masse_spec_pile*dim.get('puissance_pile_nom_W', max(dim['p_pile']))/1000)


def masse_composants_fuel(masse_fioul, ratio_reservoir_F, marge_secu):
    return masse_fioul*(1+marge_secu)*(1+ratio_reservoir_F)


def puissance_bateau_hydrogene_convergence(geo, prop, t, v, *, masse_fioul,
        masse_spec_pile, masse_spec_batterie, ratio_reservoir_H, ratio_reservoir_F,
        marge_secu, marge_batterie, fenetre, h_tot=None, max_iterations=20,
        tolerance=1e-4, dynamique=None):
    """Retourne géométrie et dimensionnement cohérents au dernier itéré.
    Tolérance relative sur le déplacement initial, boucle bornée et statut explicite.
    Ne considère pas encore la différence de masse entre moteurs, auxiliaires ou cargaison.
    """
    masse_F = masse_composants_fuel(masse_fioul, ratio_reservoir_F, marge_secu)
    geo_modif = geo.copy()
    deplacement = geo.get('rho', 1025.)*geo['volume']
    historique = []
    delta_applique = 0.
    for i in range(max_iterations):
        dim = dimensionner_hydrogene(geo_modif, prop, t, v, fenetre, marge_batterie, dynamique=dynamique)
        masse_H = masse_composants_hydrogene(dim, masse_spec_pile, masse_spec_batterie,
                                             ratio_reservoir_H, marge_secu)
        delta = float(masse_H - masse_F)
        historique.append(delta)
        if abs(delta-delta_applique) <= tolerance*deplacement:
            return geo_modif, dim, historique, True
        if i+1 == max_iterations:
            break
        geo_modif = nouvelle_geometrie(delta, geo)
        delta_applique = delta
        if h_tot is not None and max(geo_modif['T_A'],geo_modif['T_F']) >= h_tot:
            raise ValueError('Tirant d’eau recalculé supérieur ou égal à la hauteur de coque : configuration non réalisable dans ce modèle.')
    return geo_modif, dim, historique, False
