



import numpy as np
if __package__:
    from .parametres import parametres
else:
    from parametres import parametres


def calculer(t, P, p, mode="long_trajet", *,
             pas_profil=None, pas_max_reduit=1.0, dossier_matlab=None,
             details=False):
    # L'API historique à trois valeurs est conservée. Le raccord maritime
    # demande les signaux complets issus de LA MÊME simulation, sans doublon.
    if __package__:
        from .simulation import simuler
    else:
        from simulation import simuler
    r = simuler(t, P, p.copy(), mode=mode, pas_profil=pas_profil,
                pas_max_reduit=pas_max_reduit, dossier_matlab=dossier_matlab)

    # Etat de charge final (%)
    soc_final = 100.0 * float(r["SoC_final"])

    # Contributions energetiques nettes (%)
    E_totale = float(r["E_totale"])

    if E_totale > 0:

        part_pac = 100.0 * float(r["E_pac"]) / E_totale

        part_bat = 100.0 * float(r["E_bat_net"]) / E_totale

    else:

        part_pac = float("nan")
        part_bat = float("nan")

    resume = [soc_final, part_pac, part_bat]
    if details:
        return resume, r
    return resume


if __name__ == "__main__":

    t = np.array([0, 5, 10, 15, 20])
    P = np.array([0, 200, 880, 880, 200])

    p = parametres.copy()
    p["tau_pac"] = 1

    resultat = calculer(t, P, p)

    print(resultat)
