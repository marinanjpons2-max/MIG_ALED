import numpy as np


# =================================================================
# Consommation d'hydrogène sur un cycle
# =================================================================

PCI_H2 = 120.2e6        # J/kg  PCI massique du H2 (E_th = 1,256 V à 80 C)
COEF_ETA = np.array([-0.06246304, 0.12495513, -0.19565251, 0.66535258])   # eta(x), x = P/P_nom
X_MIN = 0.06                                                              # borne basse de la plage ajustée


def eta_sys(P, P_nom, coef=COEF_ETA):
    """
    Prend la puissance (valeur ou liste), la puissance nominale (float) à un instant donné, renvoie toujours une liste de rendemments
    Rendemment : Pile + Compresseur
    Puissance nette (fournie) = rendemment * puissance chimique fournie par l'hydrogène
    """
    x = np.clip(np.asarray(P, float) / P_nom, X_MIN, 1.0)
    return np.polyval(coef, x)


def debit_h2(P, P_nom, coef=COEF_ETA, pci=PCI_H2):
    """Débit massique de H2 (kg/s) : mdot = P / (eta * PCI)."""
    return np.asarray(P, float) / (eta_sys(P, P_nom, coef) * pci)


def debit_h2_max(P_nom, coef=COEF_ETA, pci=PCI_H2):
    """Débit à P = P_nom (kg/s) : P_nom / (eta(1) * PCI)."""
    return P_nom / (np.polyval(coef, 1.0) * pci)


def hydrogene(t_s, P_W, P_nom_W):
    """Renvoie eta(t), mdot(t) (kg/s) et la masse totale de H2 (kg), intégrale trapézoïdale."""
    t, P = np.asarray(t_s, float), np.asarray(P_W, float)
    eta, mdot = eta_sys(P, P_nom_W), debit_h2(P, P_nom_W)
    return eta, mdot, float(np.sum(0.5 * (mdot[1:] + mdot[:-1]) * np.diff(t)))


# =================================================================
# Exemple d'utilisation
# =================================================================


if __name__ == "__main__":
    P = np.array([8e3, 20e3, 50e3, 79e3])
    print("mdot_max (80 kW) :", round(debit_h2_max(80e3) * 1e3, 3), "g/s")
    t = np.arange(0, 101.0); Pt = 80e3 * (0.2 + 0.6 * (t > 50))
    print("masse H2 sur 100 s :", round(hydrogene(t, Pt, 80e3)[2] * 1e3, 2), "g")
    print("eta  :", np.round(eta_sys(P, 80e3), 3))
    print("mdot/mdot_max :", np.round(debit_h2(P, 80e3) / debit_h2_max(80e3), 3))

# Compatibilité avec les anciens appels.
profil_depuis_puissance = hydrogene
