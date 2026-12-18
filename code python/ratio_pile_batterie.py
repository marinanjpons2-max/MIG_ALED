"""Bilan de cycle idéal (pas de pertes batterie, convention E_u du dimensionnement).
La pile suit la moyenne glissante ; ses excédents sont écrêtés si la batterie est pleine.
Aucun arbitrage économique ni recharge en navigation depuis une source externe.
"""
import numpy as np
from consommation import debit_h2


def ratio_pile_batterie(t, p_tot, p_pile, puissance_pile_kw, capacite_batterie_kwh):
    t, p_tot, p_pile = (np.asarray(z, dtype=float) for z in (t,p_tot,p_pile))
    dt=np.diff(t)/3600
    if len(t)<2 or t.shape!=p_tot.shape or t.shape!=p_pile.shape or np.any(dt<=0) or not all(np.all(np.isfinite(z)) for z in (t,p_tot,p_pile)) or not np.isfinite(capacite_batterie_kwh) or not np.isfinite(puissance_pile_kw) or capacite_batterie_kwh<0 or puissance_pile_kw<=0:
        raise ValueError('Entrées du bilan pile-batterie invalides.')
    demande=(p_tot[:-1]+p_tot[1:])/2000
    commande=(p_pile[:-1]+p_pile[1:])/2000
    if np.any(demande<0) or np.any(commande<0): raise ValueError('Puissance négative.')
    commande=np.minimum(commande,puissance_pile_kw)
    C=capacite_batterie_kwh; stock=C; sorties=[]; entree=0.; sortie=0.; e_pile=0.; efface=0.
    tol=max(1e-8, C*1e-7)
    for h, p, q in zip(dt,demande,commande):
        e=p*h; ep=q*h
        # Si la pile produit plus que nécessaire, ne conserver que la charge admissible.
        ep_reel=min(ep,e+max(0.,C-stock))
        delta=ep_reel-e
        if stock+delta < -tol:
            raise ValueError('Batterie insuffisante pour suivre la demande : vérifier le dimensionnement.')
        stock=max(0.,min(C,stock+delta))
        entree+=max(0.,delta); sortie+=max(0.,-delta)
        e_pile+=ep_reel; efface+=ep-ep_reel; sorties.append(ep_reel/h)
    e_tot=float(np.dot(demande,dt)); e_quai=max(0.,C-stock)
    if not np.isclose(e_pile+e_quai,e_tot,rtol=1e-7,atol=1e-7): raise ValueError('Bilan énergétique incohérent.')
    # Puissance moyenne sur intervalle ; même loi eta_sys que le modèle physique.
    masse=float(np.dot(debit_h2(np.asarray(sorties)*1000,puissance_pile_kw*1000),dt*3600))
    return {'energie_bus_kwh':e_tot,'energie_pile_kwh':e_pile,'energie_batterie_decharge_kwh':sortie,
            'energie_batterie_charge_kwh':entree,'energie_quai_trajet_kwh':e_quai,'energie_pile_ecretee_kwh':efface,
            'soc_final':stock/C if C>0 else 1., 'part_pile_nette':e_pile/e_tot if e_tot else 0.,
            'part_quai_nette':e_quai/e_tot if e_tot else 0.,'masse_H2_kg':masse}
