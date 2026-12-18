"""Référence de forte puissance, construite par similitude du modèle de Stan.
Ce n'est pas une fiche constructeur ni une validation de dimensionnement marin.
"""
from copy import deepcopy
from math import ceil, sqrt, isfinite
from .parametres import parametres

# Similitude à vitesse et constantes de temps inchangées : S_P=1000, S_U=20,
# S_I=50 ; R et L multipliées par S_U/S_I. Couple, frottement et inertie x S_P.
# Capacité batterie et limites de courant choisies séparément (hypothèses).
PARAMETRES_MARITIMES = dict(parametres,
    E_0=664., R_d=.024, L=40e-6,
    kappa_1=840., kappa_2=240., R_0=.006, Q_Ah=1000.,
    J=100., f=10., C_n=8800., C_max=30000., k=5.4, L_m=.0002, R_m=.02,
    I_pac_lim=2e6/(664.+sqrt(664.**2-4*.024*1e6)),
    I_bat_decharge_lim=1000., I_bat_charge_lim=500.)
PUISSANCE_PAC_REFERENCE_W = 1e6

def configuration_reference(p_navire_W=None):
    p=deepcopy(PARAMETRES_MARITIMES)
    pn=p['C_n']*p['Omega_n']
    N=max(1,ceil(float(p_navire_W)/pn)) if p_navire_W is not None and isfinite(float(p_navire_W)) and p_navire_W>0 else 1
    return dict(parametres=p,nombre_chaines=N,puissance_nominale_pac_W=PUISSANCE_PAC_REFERENCE_W,
        tolerance_energie_propulsive=.05,mode='long_trajet',dossier_matlab=None,
        pas_profil=None,pas_max_reduit=1.,rendement_recharge_quai=1.)
