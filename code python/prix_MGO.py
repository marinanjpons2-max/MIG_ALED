import numpy as np
import pandas as pd
from scipy import stats

DENSITE_MGO = 0.845           # kg/L
PCI_MGO_MWH_T = 11.861        # MWh/t
EMISSION_CO2_T_PAR_T = 3.206  # tCO2/t
INTENSITE_MGO_WTW = 91.6      # gCO2eq/MJ
INTENSITE_REF_2020 = 91.16    # gCO2eq/MJ
AMENDE_FUELEU_EUR_T = 2400.0  # €/t_VLSFO_eq

historique = pd.DataFrame({
    "annee": np.arange(2015, 2026),
    "brent_usd": [52.35, 43.54, 54.25, 71.05, 64.34, 41.75, 70.68, 100.76, 82.48, 80.52, 69.10],
    "taux_eur_usd": [1.11, 1.11, 1.13, 1.18, 1.12, 1.14, 1.18, 1.05, 1.08, 1.08, 1.08],
    "mgo_ht_eur_t": [455, 375, 450, 555, 525, 345, 530, 965, 760, 710, 625]
})
historique["brent_eur"] = historique["brent_usd"] / historique["taux_eur_usd"]
pente, ordonnee, _, _, _ = stats.linregress(historique["brent_eur"], historique["mgo_ht_eur_t"])

annees = np.arange(2026, 2051)
jalons = np.array([2026, 2030, 2035, 2040, 2045, 2050])
EUR_USD_FUTUR = 1.10

scenarios_brent = {
    "Pessimiste (statu quo)":        np.array([72, 80, 84, 86, 88, 90]),
    "Neutre (central)":              np.array([70, 72, 70, 68, 66, 65]),
    "Optimiste (transition rapide)": np.array([68, 55, 45, 38, 34, 30]),
}

scenarios_carbone = {
    "Pessimiste (statu quo)":        np.array([70,  85,  105, 125, 150, 180]),
    "Neutre (central)":              np.array([80,  120, 170, 225, 285, 350]),
    "Optimiste (transition rapide)": np.array([90,  150, 240, 360, 500, 650]),
}


def calcul_amende_fueleu(annees_vec):
    paliers_ans = [2025, 2030, 2035, 2040, 2045, 2050]
    paliers_red = [0.02, 0.06, 0.145, 0.31, 0.62, 0.80]
    idx = np.searchsorted(paliers_ans, annees_vec, side="right") - 1
    reduction_cible = np.array(paliers_red)[idx]
    intensite_cible = INTENSITE_REF_2020 * (1.0 - reduction_cible)
    deficit = np.maximum(0.0, (INTENSITE_MGO_WTW - intensite_cible) * 42700.0)
    return (deficit / (INTENSITE_MGO_WTW * 41000.0)) * AMENDE_FUELEU_EUR_T


def generer_mgo():
    tables_detail = {}

    for sc in scenarios_brent:
        brent_usd = np.interp(annees, jalons, scenarios_brent[sc])
        brent_eur = brent_usd / EUR_USD_FUTUR
        prix_co2 = np.interp(annees, jalons, scenarios_carbone[sc])

        c_carb_t = ordonnee + pente * brent_eur
        c_co2_t = prix_co2 * EMISSION_CO2_T_PAR_T

        if "Pessimiste" in sc:
            c_feu_t = np.zeros_like(annees, dtype=float)
        elif "Neutre" in sc:
            c_feu_t = np.minimum(calcul_amende_fueleu(annees), calcul_amende_fueleu(np.array([2035]))[0])
        else:
            c_feu_t = calcul_amende_fueleu(annees)

        tot_plus_t = c_carb_t + c_co2_t + c_feu_t
        tot_moins_t = c_carb_t + c_co2_t

        df_sc = pd.DataFrame({
            "Année": annees,
            "Brent ($/bl)": np.round(brent_usd, 1),
            "Carbone EU ETS (€/tCO2)": np.round(prix_co2, 1),
            "Carburant brut (€/MWh)": np.round(c_carb_t / PCI_MGO_MWH_T, 2),
            "Taxe CO2 (€/MWh)": np.round(c_co2_t / PCI_MGO_MWH_T, 2),
            "Pénalité FuelEU (€/MWh)": np.round(c_feu_t / PCI_MGO_MWH_T, 2),
            "Total >= 5000 GT (€/MWh)": np.round(tot_plus_t / PCI_MGO_MWH_T, 2),
            "Total >= 5000 GT (€/L)": np.round((tot_plus_t / 1000.0) * DENSITE_MGO, 3),
            "Total < 5000 GT (€/MWh)": np.round(tot_moins_t / PCI_MGO_MWH_T, 2),
            "Total < 5000 GT (€/L)": np.round((tot_moins_t / 1000.0) * DENSITE_MGO, 3),
        })
        tables_detail[sc] = df_sc
        print(f"\n=== GAZOLE MARIN (MGO) — {sc} ===")
        print(df_sc.to_string(index=False))

    # Export CSV simplifié (Année + Prix)
    df_csv = pd.DataFrame({
        "Année": annees,
        "Pessimiste >=5000GT (€/MWh)": tables_detail["Pessimiste (statu quo)"]["Total >= 5000 GT (€/MWh)"],
        "Neutre >=5000GT (€/MWh)": tables_detail["Neutre (central)"]["Total >= 5000 GT (€/MWh)"],
        "Optimiste >=5000GT (€/MWh)": tables_detail["Optimiste (transition rapide)"]["Total >= 5000 GT (€/MWh)"],
        "Pessimiste <5000GT (€/MWh)": tables_detail["Pessimiste (statu quo)"]["Total < 5000 GT (€/MWh)"],
        "Neutre <5000GT (€/MWh)": tables_detail["Neutre (central)"]["Total < 5000 GT (€/MWh)"],
        "Optimiste <5000GT (€/MWh)": tables_detail["Optimiste (transition rapide)"]["Total < 5000 GT (€/MWh)"],
    })
    df_csv.to_csv("prix_mgo_diesel.csv", index=False)
    print("\nFichier CSV généré : prix_mgo_diesel.csv")


generer_mgo()