import numpy as np
from resistance_geo import Boatgeo
from resistance_prop import Boatprop
# from puissance_aux import puissance_aux

# ---------------------------------------------------------------------
# Obtention de la courbe de puissance
# ---------------------------------------------------------------------
def puissance_moteur_diesel_tab(geo, prop, V):
    """sert a calculer le debit de diesel dans consommation.py"""
    boatgeo = Boatgeo(**geo)
    boat = Boatprop.from_boatgeo(boatgeo, **prop)
    return [boat.p_moteur_diesel(boatgeo.P_E(v)) for v in V]

def puissance_dc(geo, prop, V):
    boatgeo = Boatgeo(**geo)
    boat = Boatprop.from_boatgeo(boatgeo, **prop)
    return boat.p_dc(boatgeo.P_E(V))


def puissance_tot(geo, prop, V:float, p_aux=0):
    return puissance_dc(geo, prop, V) # + puissance_aux(geo, prop, type, V)

def puissance_tot_tab(geo, prop, V, p_aux=0):
    boatgeo = Boatgeo(**geo)
    boat = Boatprop.from_boatgeo(boatgeo, **prop)
    return np.array([boat.p_dc(boatgeo.P_E(v)) * 1.1 for v in V]) # 10% de variation

