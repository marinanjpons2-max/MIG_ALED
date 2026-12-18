"""Dimensionnement. SI internes (W, J, s) ; sorties supplémentaires en kW, kWh, kg.
Aucun calcul à l'import, aucun recours à bateaux.csv.
"""
import numpy as np
from scipy.integrate import trapezoid
from pathlib import Path
from parametres import lire_profil as lire_profil_texte, volume_total
from chaine_puissance import puissance_moteur_diesel_tab
from faisabilite_convergence import puissance_bateau_hydrogene_convergence


def lire_profil(chemin, fusion_doublons=True):
    return lire_profil_texte(Path(chemin).read_text(encoding='utf-8-sig'), fusion_doublons=fusion_doublons)


def main(geo, prop, t, v, *, masse_spec_pile, masse_spec_batterie,
         ratio_reservoir_H, ratio_reservoir_F, rendement_fioul,
         marge_secu=0.25, marge_batterie=0.10, fenetre=60., h_tot=None, dynamique=None):
    t, v = np.asarray(t, dtype=float), np.asarray(v, dtype=float)
    if t.ndim != 1 or t.shape != v.shape or len(t)<2 or not np.all(np.isfinite(t)) or not np.all(np.isfinite(v)) or np.any(np.diff(t)<=0) or np.any(v<0):
        raise ValueError('Profil invalide : instants strictement croissants et vitesses non négatives requis.')
    if not 0<rendement_fioul<=1 or any(not np.isfinite(x) or x<0 for x in (masse_spec_pile,masse_spec_batterie,ratio_reservoir_H,ratio_reservoir_F,marge_secu,marge_batterie)) or fenetre<=0:
        raise ValueError('Paramètres de dimensionnement invalides.')
    # 60 s validées auparavant, adaptables au pas typique, jamais à une interruption.
    fenetre = max(float(fenetre),float(np.median(np.diff(t))))
    duree_h = (t[-1]-t[0])/3600
    p_f = np.asarray(puissance_moteur_diesel_tab(geo,prop,v))
    if not np.all(np.isfinite(p_f)) or np.any(p_f<0) or max(p_f)<=0:
        raise ValueError('Puissance mécanique fioul invalide ou nulle.')
    # Le nouveau p_moteur_diesel renvoie P_B mécanique, pas l'énergie chimique.
    energie_F = float(trapezoid(p_f,x=t)/3.6e6/rendement_fioul)
    masse_F = energie_F/12.
    geo_H, dim, historique, converge = puissance_bateau_hydrogene_convergence(
        geo,prop,t,v,masse_fioul=masse_F,masse_spec_pile=masse_spec_pile,
        masse_spec_batterie=masse_spec_batterie,ratio_reservoir_H=ratio_reservoir_H,
        ratio_reservoir_F=ratio_reservoir_F,marge_secu=marge_secu,
        marge_batterie=marge_batterie,fenetre=fenetre,h_tot=h_tot,dynamique=dynamique)
    masse_H=dim['masse_h']; stock_H=masse_H*(1+marge_secu); stock_F=masse_F*(1+marge_secu)
    pmoy_bus=float(dim.get('energie_bus_j',trapezoid(dim['p_tot'],x=t))/(t[-1]-t[0]))
    pile_nom=float(dim.get('puissance_pile_nom_W',max(dim['p_pile'])))
    moteur_nom=float(dim.get('puissance_moteur_nom_W',max(dim['p_arbre'])))
    vtot=volume_total(geo_H['L'],geo_H['B'],geo_H['volume'],h_tot,geo_H['T_A'],geo_H['T_F'])
    avertissements=list(dim.get('avertissements',[]))
    if abs(geo_H['T_A']-geo['T_A'])/((geo['T_A']+geo['T_F'])/2)>0.3:
        avertissements.append('Variation du tirant d’eau > 30 % : approximation à bords verticaux incertaine.')
    if dim['batterie_wh']==0: avertissements.append('Batterie de capacité nulle avec cette fenêtre de lissage ; vérifier le profil.')
    return {'avertissements':avertissements, 'p_moy [W]':pmoy_bus, 'Pile_max [W]':float(max(dim['p_pile'])),
        'Batterie [Wh]':dim['batterie_wh'], 'E_tot_pile [J]':dim['energie_pile_j'],
        'Masse d\'hydrogène consommée (kg)':masse_H,
        'Puissance moteur diesel [kW]':float(max(p_f)/1000),
        'Puissance moteur hydrogène [kW]':moteur_nom/1000,
        'Puissance moyenne moteur si diesel [kW]':energie_F/duree_h,
        'Pmoy_H':masse_H*33.3/duree_h, 'Pmoy_F':energie_F/duree_h,
        'Pmoy_mecanique_H':float(dim.get('energie_propulsive_j',trapezoid(dim['p_arbre'],x=t))/3.6e6/duree_h),
        'Pmoy_mecanique_F':float(trapezoid(p_f,x=t)/3.6e6/duree_h),
        'Kwpile_Paul':pile_nom/1000, 'Kwhbatterie_Paul':dim['batterie_wh']/1000,
        'E_tot_pile_kWh':dim['energie_pile_j']/3.6e6,
        'kg_réservoir_H_Paul':stock_H,'kg_réservoir_F_Paul':stock_F,
        'masse_fioul_consommee_kg':masse_F, 'V_tot_Paul':vtot,
        'geo_H':geo_H, 'fenetre_lissage_s':fenetre,'convergence':converge,
        'bilan_pile_batterie':dim['bilan_pile_batterie'], 'historique_delta_m_kg':historique,'duree_trajet_h':duree_h,
        'puissance_bus_max_kW':float(dim.get('puissance_bus_max_W',max(dim['p_tot']))/1000),
        'puissance_moyenne_bus_kW':pmoy_bus/1000,
        'rendement_fioul_utilise':rendement_fioul,
        'source_bilan':'MATLAB / Stan' if dynamique is not None else 'Historique (moyenne glissante)',
        'nombre_moteurs_H':dim.get('nombre_moteurs',1),
        'masse_stockage_H_kg':stock_H*ratio_reservoir_H,
        'masse_stockage_F_kg':stock_F*ratio_reservoir_F}
