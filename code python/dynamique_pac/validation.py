"""Comparer les deux modeles sur le profil de main.py, puis tester la convergence.
Ne pas importer main.py : ce dernier lance les simulations et les graphiques.
"""
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
if __package__:
    from .parametres import parametres
    from .simulation import simuler
else:
    from parametres import parametres
    from simulation import simuler

def cli():
    # Commencer par un seul tau : le modele precis reste couteux.
    t = np.array([0., 5., 10., 15., 20.])
    P = np.array([0., 200., 880., 880., 200.])
    p = parametres.copy()
    p['tau_pac'] = 5.
    p['antiwindup_reduit'] = 0  # comparaison a commande PI identique

    precis = simuler(t, P, p, mode='transitoire')
    reduit = simuler(t, P, p, mode='long_trajet', pas_max_reduit=0.1)
    fin = simuler(t, P, p, mode='long_trajet', pas_max_reduit=0.05,
                  rel_tol_reduit=1e-6, abs_tol_reduit=1e-8)

    cles = ['E_pac', 'E_bat_decharge', 'E_bat_charge', 'E_bat_net', 'E_totale',
            'E_prop', 'P_pac_max', 'P_bat_decharge_max', 'P_bat_charge_max',
            'I_pac_max', 'I_bat_max', 'SoC_final', 'Amplitude_SoC',
            'erreur_max', 'erreur_RMS', 'temps_simulink', 'temps_calcul']
    lignes = []
    for cle in cles:
        a, b, c = precis[cle], reduit[cle], fin[cle]
        # Les energies quasi nulles s'evaluent en valeur absolue (J), pas en %.
        ecart = 100*abs(b-a)/abs(a) if abs(a)>1e-9 else np.nan
        conv = 100*abs(c-b)/abs(c) if abs(c)>1e-9 else np.nan
        lignes.append([cle, a, b, c, abs(b-a), ecart, abs(c-b), conv])
    tab = pd.DataFrame(lignes, columns=['indicateur','precis','reduit','reduit_affine',
                         'ecart_abs','ecart_pct','convergence_abs','convergence_pct'])
    print(tab.to_string(index=False))
    tab.to_csv('validation_reduit.csv', sep=';', decimal=',', index=False, encoding='utf-8-sig')
    print('Ecarts SoC final (points de %):', 100*abs(reduit['SoC_final']-precis['SoC_final']))
    print('Residu bilan moteur (J):', reduit['residu_energie'])
    print('Residu bilan batterie (J):', reduit['residu_energie_bat'])
    print('Max |I_m| (A):', np.max(np.abs(reduit['I_m'])), 'limite:', p['C_max']/p['k'])
    print('alpha min/max:', np.min(reduit['alpha_m']), np.max(reduit['alpha_m']))
    print('duty boost min/max:', np.min(reduit['duty_boost']), np.max(reduit['duty_boost']))

    fig, axes = plt.subplots(3, 2, sharex=True, figsize=(12, 8))
    for ax, cle, unite in zip(axes.flat, ['P_pac','P_bat','I_pac','I_bat','SoC','Omega_mes'],
                             ['W','W','A','A','1','rad/s']):
        cle_t = 't_vitesse' if cle=='Omega_mes' else 't_'+cle
        # Sous-echantillonnage seulement pour l'affichage, jamais pour les bilans.
        stride = max(1, len(precis[cle])//20000)
        ax.plot(precis[cle_t][::stride], precis[cle][::stride], label='Precis', alpha=.7)
        ax.plot(reduit[cle_t], reduit[cle], '--', label='Reduit')
        ax.set_title(cle); ax.set_ylabel(unite); ax.grid(); ax.legend()
    for ax in axes[-1]: ax.set_xlabel('Temps (s)')
    fig.tight_layout(); plt.show()


if __name__ == "__main__":
    cli()
