"""
Donne en première approximation, à partir de la puissance demandée par le bus, le dimensionnement de la pile avec plusieurs simulations et de la batterie
L'idée est de lisser la courbe (en première approche avec fenetre = intervale total pour avoir la moyenne), ce qui permet d'avoir une idée de ce que doit fournir la pile avec P_min et P_max qui lui sera demandé ainsi que les variations.

On peut dimensionner avec plusieurs méthodes pour la puissance de la pile

Sortie :
- Puissance moyenne requise
- Puissance maximale requise
- Puissance minimale requise
- Rampe requise

(
- Heures de fonctionnement
- % de puissance
- Énergie fournie
)

Ce code renvoie également P_bat demandée à la batterie pour pouvoir la dimensionner

LES UNITES SONT DES SECONDES ET DES WATTS
"""
import numpy as np
from scipy.integrate import trapezoid, cumulative_trapezoid

# =================================================================
# DIFFERENTS PROFILES POUR LA PILE
# =================================================================

def p_moy(t, p_dc):
    return trapezoid(x=t, y=p_dc) / (t[-1] - t[0])

def p_moyg(t, p_dc, fenetre=60):
    """
    fenetre en secondes
    """
    t = np.asarray(t, dtype=float)
    p_dc = np.asarray(p_dc, dtype=float)
    if fenetre <= 0 or len(t) != len(p_dc) or len(t) == 0:
        raise ValueError("Fenêtre et profils invalides.")
    # Même moyenne arithmétique causale que la version fournie, en O(n log n).
    debut = np.searchsorted(t, t-fenetre, side="left")
    fin = np.arange(1, len(t)+1)
    cumul = np.r_[0., np.cumsum(p_dc)]
    return np.clip((cumul[fin]-cumul[debut])/(fin-debut), 0., None)


def p_nulle(t, p_dc):
    return np.zeros_like(t, dtype=float)

def p_pb_ordre1(t, p_dc, tau=60):
    """Filtre passe-bas du 1er ordre, constante de temps tau en s."""
    p = np.empty(len(t))
    p[0] = max(p_dc[0], 0.0)
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        p[i] = max(p[i - 1] + dt / (tau + dt) * (p_dc[i] - p[i - 1]), 0.0)
    return p

def p_pb_ordre2(t, p_dc, retard=60, zeta=1.0):
    """Filtre passe-bas du 2e ordre, réglé par son retard moyen [s] et son amortissement zeta.
    zeta = 1 : aucun dépassement (équivaut à deux passe-bas du 1er ordre de retard/2 en cascade).
    zeta < 1 : rampe plus douce, mais la pile dépasse la demande."""
    t = np.asarray(t, dtype=float)
    p_dc = np.asarray(p_dc, dtype=float)
    w = 2 * zeta / retard                      # pulsation propre ω0 [rad/s] : retard = 2ζ/ω0
    p = np.empty(len(t))
    p[0] = max(p_dc[0], 0.0)
    v = 0.0                                    # rampe de la pile dp/dt [W/s], nulle au départ
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        # Euler implicite sur (p, v) : stable quel que soit dt
        v = (v + w**2 * dt * (p_dc[i] - p[i - 1])) / (1 + 2 * zeta * w * dt + (w * dt) ** 2)
        p[i] = p[i - 1] + dt * v
        if p[i] < 0:                           # la pile ne peut pas absorber de puissance
            p[i], v = 0.0, 0.0
    return p


def p_f(t, p_dc, periode_coupure=360):
    """Filtre de Fourier : la pile garde les variations plus lentes que periode_coupure [s],
    la batterie prend les plus rapides. Gain gaussien : ni oscillation ni dépassement.
    Non causal (la pile anticipe la demande) : pour dimensionner, pas pour piloter."""
    t = np.asarray(t, dtype=float)
    p_dc = np.asarray(p_dc, dtype=float)

    # 1. Grille régulière, exigée par la FFT. Chaque case reçoit la moyenne de p_dc sur sa durée,
    #    tirée de l'énergie cumulée : l'énergie est conservée même si le pas d'origine varie.
    pas = np.diff(t)
    dt = min(np.median(pas[pas > 0]), periode_coupure / 20)
    n = max(int(np.ceil((t[-1] - t[0]) / dt)), 2)
    bords = np.linspace(t[0], t[-1], n + 1)
    dt = bords[1] - bords[0]
    energie = np.interp(bords, t, cumulative_trapezoid(p_dc, t, initial=0.0))
    p_u = np.diff(energie) / dt

    # 2. Prolongement en miroir : la FFT suppose le signal périodique ; ainsi il n'a pas de saut
    #    entre la fin et le début, donc pas d'artefact aux bords.
    x = np.concatenate([p_u, p_u[::-1]])

    # 3. Filtrage : gain 1 à f = 0 (la moyenne est conservée), 1/√2 à f_c = 1/periode_coupure.
    #    Couper net (gain = f <= f_c) ferait osciller la pile autour des sauts (Gibbs).
    f = np.fft.rfftfreq(len(x), d=dt)
    gain = 2.0 ** (-0.5 * (f * periode_coupure) ** 2)
    y = np.fft.irfft(np.fft.rfft(x) * gain, n=len(x))[:n]

    # 4. Retour aux instants d'origine
    centres = bords[:-1] + dt / 2
    return np.clip(np.interp(t, centres, y), 0.0, None)

def p_pl(t, p_dc, pente_max=10):
    """Suit la demande avec une variation limitée à pente_max W/s.
    ATTENTION : LORS DU DIMENSIONNEMENT DE LA PILE, CETTE FONCTION NE PEUT PAS CORRECTEMENT SERVIR CAR IL FAUT AVOIR CHOISI LA PILE
    """
    p = np.empty(len(t))
    p[0] = max(p_dc[0], 0.0)
    for i in range(1, len(t)):
        dp_max = pente_max * (t[i] - t[i - 1])
        p[i] = max(p[i - 1] + np.clip(p_dc[i] - p[i - 1], -dp_max, dp_max), 0.0)
    return p

METHODES = {
    "Moyenne" : p_moy,
    "Moyenne glissante": p_moyg,
    "Puissance nulle" : p_nulle,
    "Passe-bas ordre 1" : p_pb_ordre1,
    "Passe-bas ordre 2" : p_pb_ordre2,
    "Fourier" : p_f,
    "Pente limitee" : p_pl,
}


# =================================================================
# MISE EN PLACE DU CAHIER DES CHARGES
# =================================================================

def besoin_pile(t, p_pile):
    """Besoins de la pile en kW"""
    return {"p_moy" : p_moy(t, p_pile) / 1e3,
            "p_min" : min(p_pile) / 1e3,
            "p_max" : max(p_pile) / 1e3,
            "rampe" : max([abs( (p_pile[i+1] - p_pile[i]) / (t[i+1] - t[i]) ) for i in range(len(t) - 1)]) / 1e3
            }


# =================================================================
# SIMULATION (Fonction pas utilisée dans main, mais utile si besoin)
# =================================================================

def pac(t, p_dc, method, **params):
    """
    Chaque element de t est en secondes

    POUR LA METHODE MOYENNE : t, p_dc
    POUR LA MOYENNE GLISSANTE : t, p_dc, fenetre
    POUR LA METHODE PASSE-BAS : t, p_dc, tau
    AJOUTER LES NOUVELLES MÉTHODES
    """
    if method not in METHODES:
        raise ValueError(f"Méthode inconnue : {method}. Choix possibles : {list(METHODES)}")
    if len(t) != len(p_dc):
        raise ValueError("Les longueurs de t et de p_dc sont différentes")
    p_pile = METHODES[method](t=t, p_dc=p_dc, **params)
    return besoin_pile(t, p_pile)

# Compatibilité avec le nom antérieur.
p_pb = p_pb_ordre1
