"""Étude multi-tau : API réutilisable et script historique en ligne de commande."""
import numpy as np
import pandas as pd
import math
if __package__:
    from .parametres import parametres
    from .simulation import simuler
else:
    from parametres import parametres
    from simulation import simuler

indicateurs = [

    # --------------------------------------------------------
    # BILANS ENERGETIQUES
    # --------------------------------------------------------

    ("BILANS ENERGETIQUES", None, None),

    ("Energie PAC (Wh)", "E_pac", 1/3600),

    ("Energie batterie decharge (Wh)",
     "E_bat_decharge", 1/3600),

    ("Energie batterie charge (Wh)",
     "E_bat_charge", 1/3600),

    ("Energie nette batterie (Wh)",
     "E_bat_net", 1/3600),

    ("Energie totale nette (Wh)",
     "E_totale", 1/3600),

    ("Energie propulsive reelle (Wh)", "E_prop", 1/3600),

    ("Energie propulsive demandee (Wh)", "E_prop_consigne", 1/3600),

    ("Part energetique PAC (%)",
     "Part_pac", 1),

    ("Part energetique batterie (%)",
     "Part_bat", 1),


    # --------------------------------------------------------
    # INDICATEURS DE DIMENSIONNEMENT
    # --------------------------------------------------------

    ("DIMENSIONNEMENT", None, None),

    ("Puissance maximale PAC (W)",
     "P_pac_max", 1),

    ("Puissance maximale decharge batterie (W)",
     "P_bat_decharge_max", 1),

    ("Puissance maximale charge batterie (W)",
     "P_bat_charge_max", 1),

    ("Courant maximal PAC (A)",
     "I_pac_max", 1),

    ("Courant maximal batterie (A)",
     "I_bat_max", 1),

    ("SoC initial (%)",
     "SoC_initial", 100),

    ("SoC final (%)",
     "SoC_final", 100),

    ("SoC minimal atteint (%)",
     "SoC_min", 100),

    ("SoC maximal atteint (%)",
     "SoC_max", 100),

    ("Variation nette SoC (points %)",
     "Delta_SoC", 100),

    ("Amplitude SoC (points %)",
     "Amplitude_SoC", 100),

    ("Respect des limites SoC",
     "SoC_valide", 1),


    # --------------------------------------------------------
    # QUALITE DE L'ASSERVISSEMENT
    # --------------------------------------------------------

    ("QUALITE DE L'ASSERVISSEMENT", None, None),

    ("Erreur maximale (rad/s)",
     "erreur_max", 1),

    ("Erreur absolue moyenne (rad/s)",
     "erreur_moyenne", 1),

    ("Erreur RMS (rad/s)",
     "erreur_RMS", 1),

    ("Erreur RMS relative (%)",
     "erreur_relative", 1),

    ("TEMPS DE CALCUL", None, None),
    ("Temps Simulink (s)", "temps_simulink", 1),
    ("Temps total par simulation (s)", "temps_calcul", 1)
]


def lancer_etude(t, P, p, tau_values, mode='long_trajet', *, pas_profil=None,
                 pas_max_reduit=1.0, dossier_matlab=None, progression=None):
    tau_values = [float(tau) for tau in tau_values]
    if not tau_values or len(set(tau_values)) != len(tau_values) or any(not np.isfinite(tau) or tau<=0 for tau in tau_values):
        raise ValueError('Donner des constantes de temps distinctes, positives et finies.')
    etude = {}
    for i, tau in enumerate(tau_values):
        param = dict(p, tau_pac=tau)
        r = simuler(t, P, param, mode=mode, pas_profil=pas_profil,
                   pas_max_reduit=pas_max_reduit, dossier_matlab=dossier_matlab)
        r['Part_pac'] = 100*r['E_pac']/r['E_totale'] if r['E_totale']>0 else np.nan
        r['Part_bat'] = 100*r['E_bat_net']/r['E_totale'] if r['E_totale']>0 else np.nan
        etude[tau] = r
        if progression is not None:
            progression(i+1, len(tau_values))
    return etude


def tableaux(etude):
    sections = {}
    for titre, cle, facteur in indicateurs:
        if cle is None:
            section = titre
            sections[section] = {}
        else:
            sections[section][titre] = {f'{tau:g} s': ('Oui' if r[cle] else 'Non') if cle=='SoC_valide' else r[cle]*facteur for tau,r in etude.items()}
    return {nom:pd.DataFrame.from_dict(lignes, orient='index') for nom,lignes in sections.items()}


def cli():
    import matplotlib.pyplot as plt
    # ============================================================
    # 1. PROFIL DE NAVIGATION ET PARAMETRES DE L'ETUDE
    # ============================================================

    # Temps (s)
    t = np.array([0, 5, 10, 15, 20])

    # Puissance propulsive demandee (W)
    P = np.array([0, 200, 880, 880, 200])

    # Constantes de temps de la PAC a etudier (s)
    tau_values = [1,5,10]

    # Choisir "transitoire" (modele precis) ou "long_trajet" (modele reduit)
    mode = "long_trajet"
    # None : grille historique pour essais courts, 1 s pour longs trajets.
    pas_profil = None
    pas_max_reduit = 1.0

    # Nombre de simulations
    n = len(tau_values)


    # ============================================================
    # 2. LANCEMENT DES SIMULATIONS
    # ============================================================

    etude = lancer_etude(t, P, parametres, tau_values, mode=mode,
                         pas_profil=pas_profil, pas_max_reduit=pas_max_reduit)


    # ============================================================
    # 4. FONCTION GENERIQUE D'AFFICHAGE
    # ============================================================

    # Cette fonction permet de tracer les courbes de courant,
    # de tension, de puissance et de SoC sans repeter le code.

    def tracer_fenetre(titre, signaux, unite):

        # Organisation automatique des graphiques
        n_colonnes = 2
        n_lignes = math.ceil(n / n_colonnes)

        fig, axes = plt.subplots(
            n_lignes,
            n_colonnes,
            figsize=(13, 3 * n_lignes),
            sharex=True,
            sharey=True,
            squeeze=False
        )

        fig.suptitle(titre, fontsize=15)

        fig.canvas.manager.set_window_title(titre)

        axes = axes.flatten()

        for i, tau in enumerate(tau_values):

            r = etude[tau]
            ax = axes[i]

            for nom, legende, facteur in signaux:

                ax.plot(
                    r["t_" + nom],
                    facteur * r[nom],
                    label=legende
                )

            ax.set_title(f"tau PAC = {tau} s")
            ax.set_ylabel(unite)
            ax.set_xlabel("Temps (s)")
            ax.legend()
            ax.grid()

            # Affichage des limites de SoC
            if signaux[0][0] == "SoC":

                ax.axhline(
                    100 * parametres["SoC_min"],
                    linestyle="--",
                    color="red",
                    label="SoC min"
                )

                ax.axhline(
                    100 * parametres["SoC_max"],
                    linestyle="--",
                    color="orange",
                    label="SoC max"
                )

                ax.legend()

        # Suppression des graphiques inutilises
        for i in range(n, len(axes)):
            fig.delaxes(axes[i])

        fig.tight_layout(rect=[0, 0, 1, 0.95])

        return fig


    # ============================================================
    # 5. FENETRE 1 : COURANTS
    # ============================================================

    tracer_fenetre(
        "Courants PAC et batterie",
        [
            ("I_pac", "PAC", 1),
            ("I_bat", "Batterie", 1)
        ],
        "Courant (A)"
    )


    # ============================================================
    # 6. FENETRE 2 : TENSIONS
    # ============================================================

    tracer_fenetre(
        "Tensions PAC et batterie",
        [
            ("U_pac", "PAC", 1),
            ("U_bat", "Batterie", 1)
        ],
        "Tension (V)"
    )


    # ============================================================
    # 7. FENETRE 3 : PUISSANCES
    # ============================================================

    tracer_fenetre(
        "Puissances PAC et batterie",
        [
            ("P_pac", "PAC", 1),
            ("P_bat", "Batterie", 1)
        ],
        "Puissance (W)"
    )


    # ============================================================
    # 8. FENETRE 4 : ETAT DE CHARGE
    # ============================================================

    tracer_fenetre(
        "Evolution du SoC de la batterie",
        [
            ("SoC", "SoC", 100)
        ],
        "SoC (%)"
    )


    # ============================================================
    # 9. FENETRE 5 : QUALITE DE L'ASSERVISSEMENT
    # ============================================================

    fig, axes = plt.subplots(
        n,
        2,
        figsize=(13, 2.8 * n),
        sharex=True,
        sharey="col",
        squeeze=False
    )

    fig.suptitle("Validation de l'asservissement", fontsize=15)

    fig.canvas.manager.set_window_title(
        "Validation de l'asservissement"
    )

    for i, tau in enumerate(tau_values):

        r = etude[tau]

        # --------------------------------------------------------
        # Colonne de gauche : suivi de vitesse
        # --------------------------------------------------------

        axes[i, 0].plot(
            r["t_vitesse"],
            r["Omega_ref"],
            linestyle="--",
            label="Consigne"
        )

        axes[i, 0].plot(
            r["t_vitesse"],
            r["Omega_mes"],
            label="Vitesse mesuree"
        )

        axes[i, 0].set_title(f"Vitesses - tau = {tau} s")
        axes[i, 0].set_ylabel("Vitesse (rad/s)")
        axes[i, 0].legend()
        axes[i, 0].grid()

        # --------------------------------------------------------
        # Colonne de droite : erreur d'asservissement
        # --------------------------------------------------------

        axes[i, 1].plot(
            r["t_vitesse"],
            r["erreur"],
            label="Erreur"
        )

        axes[i, 1].axhline(
            0,
            linestyle="--",
            color="black"
        )

        axes[i, 1].set_title(
            f"Erreur - tau = {tau} s"
            f" | RMS = {r['erreur_RMS']:.3f} rad/s"
        )

        axes[i, 1].set_ylabel("Erreur (rad/s)")
        axes[i, 1].legend()
        axes[i, 1].grid()

    axes[-1, 0].set_xlabel("Temps (s)")
    axes[-1, 1].set_xlabel("Temps (s)")

    fig.tight_layout(rect=[0, 0, 1, 0.97])


    # ============================================================
    # 10. CONSTRUCTION DU TABLEAU COMPARATIF
    # ============================================================

    # Pour chaque indicateur :
    # (Nom affiche, cle dans resultats, facteur de conversion)

    # Construction des lignes du tableau

    donnees = {}

    for titre, cle, facteur in indicateurs:

        ligne = []

        for tau in tau_values:

            if cle is None:

                ligne.append("")

            elif cle == "SoC_valide":

                if etude[tau][cle]:
                    ligne.append("Oui")
                else:
                    ligne.append("Non")

            else:

                valeur = etude[tau][cle] * facteur

                ligne.append(valeur)

        donnees[titre] = ligne


    # Creation du DataFrame

    tableau = pd.DataFrame.from_dict(
        donnees,
        orient="index",
        columns=[f"{tau} s" for tau in tau_values]
    )


    # ============================================================
    # 11. FENETRE 6 : AFFICHAGE DU TABLEAU
    # ============================================================

    fig, ax = plt.subplots(
        figsize=(max(13, 5 + 1.3*n), 11)
    )

    fig.canvas.manager.set_window_title(
        "Tableau comparatif"
    )

    ax.axis("off")

    ax.set_title(
        "Comparaison des configurations PAC-batterie",
        fontsize=15,
        pad=20
    )


    # Mise en forme des valeurs numeriques

    def formater(valeur):

        if isinstance(valeur, (int, float, np.number)):

            if not np.isfinite(valeur):
                return "N/A"

            return f"{valeur:.4f}"

        return str(valeur)


    cellules = [
        [formater(v) for v in ligne]
        for ligne in tableau.values
    ]


    # Creation du tableau graphique

    table = ax.table(
        cellText=cellules,
        rowLabels=tableau.index,
        colLabels=tableau.columns,
        cellLoc="center",
        rowLoc="left",
        loc="center"
    )

    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.6)


    # Mise en forme des titres de sections

    sections = [
        i + 1
        for i, (_, cle, _) in enumerate(indicateurs)
        if cle is None
    ]

    for (ligne, colonne), cellule in table.get_celld().items():

        cellule.set_edgecolor("#CCCCCC")

        if ligne == 0:

            cellule.set_facecolor("#DCE5EF")
            cellule.set_text_props(weight="bold")

        elif ligne in sections:

            cellule.set_facecolor("#DCE5EF")
            cellule.set_text_props(weight="bold")

        elif ligne % 2 == 0:

            cellule.set_facecolor("#F4F4F4")


    # Ajustement des largeurs
    table.auto_set_column_width(
        col=list(range(-1, n))
    )

    fig.tight_layout()


    # ============================================================
    # 12. EXPORTATION ET AFFICHAGE DES RESULTATS
    # ============================================================

    # Affichage du tableau dans le terminal
    print("\n===== TABLEAU COMPARATIF =====\n")
    print(tableau.to_string())

    # Exportation du tableau au format CSV
    # Compatible avec Excel en configuration francaise

    tableau.to_csv(
        f"resultats_etude_tau_{mode}.csv",
        sep=";",
        decimal=",",
        encoding="utf-8-sig"
    )

    print(f"\nTableau exporte dans resultats_etude_tau_{mode}.csv")

    # Affichage simultane des six fenetres
    plt.show()


if __name__ == '__main__':
    cli()
