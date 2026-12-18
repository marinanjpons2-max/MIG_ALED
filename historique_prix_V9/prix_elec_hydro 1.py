import numpy as np
import pandas as pd

JALONS = np.array([2026, 2030, 2035, 2040, 2045, 2050])

SCENARIOS_CARBONE = {
    "Pessimiste (statu quo)": [70, 85, 105, 125, 150, 180],
    "Neutre (central)": [80, 120, 170, 225, 285, 350],
    "Optimiste (transition rapide)": [90, 150, 240, 360, 500, 650],
}

FILIERES_ELEC = ["Nucléaire", "Hydraulique", "Vent", "Solaire", "Importation", "Thermique"]
MIX_ELEC_2026 = np.array([57.0, 11.0, 11.0, 7.0, 6.0, 8.0])

SCENARIOS_MIX_2050 = {
    "Pessimiste (statu quo)":        [19.0,  9.0, 21.0, 18.0, 15.0, 18.0],
    "Neutre (central)":              [30.0, 12.0, 25.0, 20.0,  8.0,  5.0],
    "Optimiste (transition rapide)": [36.0, 14.0, 27.0, 18.0,  4.0,  1.0],
}

LCOE_JALONS = {
    "Nucléaire":   np.array([60.0, 61.0, 63.0, 65.0, 67.0, 68.0]),
    "Hydraulique": np.array([45.0, 46.0, 47.0, 48.0, 49.0, 50.0]),
    "Vent":        np.array([68.0, 63.0, 59.0, 56.0, 54.0, 52.0]),
    "Solaire":     np.array([55.0, 48.0, 44.0, 41.0, 39.0, 38.0]),
    "Importation": np.array([92.0, 90.0, 88.0, 86.0, 85.0, 84.0]),
    "Thermique":   np.array([85.0, 87.0, 89.0, 91.0, 93.0, 95.0]),
}

FACTEUR_EMISSION_THERMIQUE = 0.37  # tCO2/MWh électrique


def generer_elec_h2(annee_depart=2026, duree=24, facteur_charge=0.41, turpe=11.5, accise=20.50):
    annees = np.arange(int(annee_depart) + 1, int(annee_depart) + int(duree) + 1)
    coeff_pilotage = 0.55 + 0.45 * float(facteur_charge)
    tables_detail = {}

    for sc, mix_50 in SCENARIOS_MIX_2050.items():
        mix_2050 = np.asarray(mix_50, dtype=float)
        parts = np.zeros((len(annees), len(FILIERES_ELEC)))
        for i in range(len(FILIERES_ELEC)):
            parts[:, i] = np.interp(annees, [2026, 2050], [MIX_ELEC_2026[i], mix_2050[i]]) / 100.0

        cout_lcoe = sum(parts[:, i] * np.interp(annees, JALONS, LCOE_JALONS[f]) for i, f in enumerate(FILIERES_ELEC))
        prix_co2 = np.interp(annees, JALONS, SCENARIOS_CARBONE[sc])
        cout_carbone = parts[:, 5] * FACTEUR_EMISSION_THERMIQUE * prix_co2
        cout_systeme = 8.0 + 25.0 * ((parts[:, 2] + parts[:, 3]) ** 2)

        # Pilotage heures creuses (CF = 41%) + accise industrielle pleine (20,50 €/MWh)
        prix_mwh = coeff_pilotage * (cout_lcoe + cout_carbone + cout_systeme) + turpe + accise

        df_sc = pd.DataFrame({
            "Année": annees,
            "Nucléaire (%)": np.round(parts[:, 0] * 100, 1),
            "Hydraulique (%)": np.round(parts[:, 1] * 100, 1),
            "Vent (%)": np.round(parts[:, 2] * 100, 1),
            "Solaire (%)": np.round(parts[:, 3] * 100, 1),
            "Importation (%)": np.round(parts[:, 4] * 100, 1),
            "Thermique (%)": np.round(parts[:, 5] * 100, 1),
            "Prix élec H2 (€/MWh)": np.round(prix_mwh, 2),
            "Prix élec H2 (€/kWh)": np.round(prix_mwh / 1000.0, 4),
        })
        tables_detail[sc] = df_sc
        print(f"\n=== ÉLECTRICITÉ ÉLECTROLYSE H2 — {sc} ===")
        print(df_sc.to_string(index=False))

    # Export CSV simplifié (Année + Prix)
    df_csv = pd.DataFrame({
        "Année": annees,
        "Pessimiste (€/kWh)": tables_detail["Pessimiste (statu quo)"]["Prix élec H2 (€/kWh)"],
        "Neutre (€/kWh)": tables_detail["Neutre (central)"]["Prix élec H2 (€/kWh)"],
        "Optimiste (€/kWh)": tables_detail["Optimiste (transition rapide)"]["Prix élec H2 (€/kWh)"],
    })
    df_csv.to_csv("prix_elec_h2.csv", index=False)
    print("\nFichier CSV généré : prix_elec_h2.csv")


generer_elec_h2()