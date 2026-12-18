

import math
from time import perf_counter
import numpy as np
from scipy.integrate import trapezoid
from pathlib import Path
from threading import RLock
from functools import wraps
import atexit

# MATLAB est optionnel pour le reste de l'interface. Une session dédiée,
# sérialisée, démarre uniquement lors du premier calcul.
_eng = None
_dossier_actif = None
_lock = RLock()


def verifier_fichiers(mode, dossier_matlab=None):
    if mode not in ('transitoire', 'long_trajet'):
        raise ValueError('Mode MATLAB inconnu.')
    dossier = Path(dossier_matlab).expanduser().resolve() if dossier_matlab else Path(__file__).resolve().parent / 'modeles_matlab'
    modele = 'PAC_DC_boost' if mode == 'transitoire' else 'PAC_DC_reduit'
    requis = ['untitled2.m', modele + '.slx']
    # Le modèle réduit fourni contient déjà la fonction MATLAB intégrée.
    absents = [nom for nom in requis if not (dossier / nom).is_file()]
    if absents:
        raise FileNotFoundError('Fichiers MATLAB manquants dans {} : {}. Copier également les scripts et fonctions MATLAB associés.'.format(dossier, ', '.join(absents)))
    return dossier


def _moteur_matlab(dossier):
    global _eng, _dossier_actif
    try:
        import matlab.engine
    except ImportError as e:
        raise RuntimeError('MATLAB Engine for Python absent : installer la version compatible avec MATLAB et Python (voir MODE_D_EMPLOI.md).') from e
    if _eng is None:
        _eng = matlab.engine.start_matlab()
    if _dossier_actif != dossier:
        _eng.eval("bdclose('all')", nargout=0)
        _dossier_actif = dossier
    _eng.cd(str(dossier), nargout=0)
    _eng.eval('clearvars', nargout=0)
    return _eng, matlab


def fermer_matlab():
    global _eng, _dossier_actif
    with _lock:
        if _eng is not None:
            try:
                _eng.quit()
            finally:
                _eng = None
                _dossier_actif = None


atexit.register(fermer_matlab)


def _serialiser(fonction):
    @wraps(fonction)
    def appel(*args, **kwargs):
        with _lock:
            return fonction(*args, **kwargs)
    return appel


# ==========================================
# 2. FONCTION DE RECUPERATION DES COURBES
# ==========================================
def recuperer_signal(eng, nom):

    temps = np.array(
        eng.eval(f"out.{nom}.Time")
    ).flatten()

    valeurs = np.array(
        eng.eval(f"out.{nom}.Data")
    ).squeeze()

    return temps, valeurs


# ==========================================
# FONCTION PRINCIPALE DE SIMULATION
# ==========================================

@_serialiser
def simuler(t, P, parametres, mode="transitoire", *,
            pas_profil=None, pas_max_reduit=1.0, rel_tol_reduit=1e-5,
            abs_tol_reduit=1e-7, dossier_matlab=None):

    debut = perf_counter()
    if mode not in ("transitoire", "long_trajet"):
        raise ValueError("Mode inconnu : choisir transitoire ou long_trajet.")
    parametres = parametres.copy()
    if mode == "long_trajet":
        defaut = {"I_pac_lim": float("inf"),
                  "I_bat_decharge_lim": float("inf"),
                  "I_bat_charge_lim": float("inf"),
                  "antiwindup_reduit": 1, "T_aw": 0.1}
        for nom, valeur in defaut.items():
            parametres.setdefault(nom, valeur)
        for nom in ("J", "k", "R_m", "R_d", "R_0", "Q_Ah", "tau_pac",
                    "E_0", "C_max", "C_n", "Omega_n", "T_aw", "f"):
            if not np.isfinite(parametres[nom]) or parametres[nom] <= 0:
                raise ValueError(f"{nom} doit etre strictement positif et fini.")
        for nom in ("I_pac_lim", "I_bat_decharge_lim", "I_bat_charge_lim"):
            if np.isnan(parametres[nom]) or parametres[nom] < 0:
                raise ValueError(f"{nom} doit etre positif ou nul.")
        if not (0 <= parametres["SoC_min"] <= parametres["SoC_0"]
                <= parametres["SoC_max"] <= 1):
            raise ValueError("Bornes et condition initiale du SoC invalides.")
        if (not np.isfinite(pas_max_reduit) or pas_max_reduit <= 0
                or not np.isfinite(rel_tol_reduit) or rel_tol_reduit <= 0
                or not np.isfinite(abs_tol_reduit) or abs_tol_reduit <= 0):
            raise ValueError("Pas maximal et tolerances strictement positifs et finis.")

    t = np.asarray(t, dtype=float)
    P = np.asarray(P, dtype=float)

    # --------------------------------------
    # 1. Verification des donnees d'entree
    # --------------------------------------

    if t.ndim != 1 or P.ndim != 1:
        raise ValueError("t et P doivent etre des vecteurs.")

    if len(t) != len(P) or len(t) < 2:
        raise ValueError("Profil de navigation invalide.")

    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(P)):
        raise ValueError("Les donnees doivent etre finies.")

    if t[0] != 0 or np.any(np.diff(t) <= 0):
        raise ValueError("Le temps doit partir de 0 et etre croissant.")

    if np.any(P < 0):
        raise ValueError("La puissance doit etre positive ou nulle.")

    # Protection explicite contre des simulations dont la taille est excessive.
    if pas_profil is not None:
        if not np.isfinite(pas_profil) or pas_profil <= 0:
            raise ValueError('Pas de profil positif et fini requis.')
        if len(t) + t[-1]/pas_profil > 2_000_000:
            raise ValueError('Profil interpolé trop grand : augmenter le pas du profil.')
    if mode == 'transitoire':
        T_s = parametres['T_s']
        tau_min = min(parametres['tau_filtre'], T_s, parametres['tau_pac'])
        dt = T_s / (2 * math.ceil(5*T_s/tau_min))
        if t[-1]/dt > 20_000_000:
            raise ValueError('Plus de 20 millions de pas fixes : utiliser le mode long trajet ou un extrait plus court.')
    else:
        pas = pas_profil if pas_profil is not None else 1.0
        if not np.isfinite(pas) or pas <= 0:
            raise ValueError('Pas de profil positif et fini requis.')
        if len(t) + t[-1]/pas > 2_000_000 or t[-1]/pas_max_reduit > 2_000_000:
            raise ValueError('Trajet trop long pour les pas choisis : augmenter le pas de profil et/ou le pas maximal du solveur réduit, puis vérifier la convergence.')
    dossier = verifier_fichiers(mode, dossier_matlab)
    eng, matlab = _moteur_matlab(dossier)

    # ==========================================
    # 2. Transmission des paramètres physiques
    # ==========================================
    print("envoie paramètres")
    for nom, valeur in parametres.items():

        eng.workspace[nom] = float(valeur)


    # Calcul des parametres derives

    eng.run("untitled2.m", nargout=0)
    if "k_Q_charge" in parametres:
        k_Q_fixe = float(parametres["k_Q_charge"])
        if not np.isfinite(k_Q_fixe) or k_Q_fixe <= 0:
            raise ValueError("k_Q_charge doit etre strictement positif et fini.")
        eng.workspace["k_Q"] = k_Q_fixe
    print("paramètres envoyés.")

    # ==========================================
    # 3. Construction des consignes
    # ==========================================
    print("construction consigne")
    J = parametres["J"]
    f = parametres["f"]

    k_Q = parametres.get("k_Q_charge", parametres["C_n"] / parametres["Omega_n"]**2)

    # Ancienne grille pour les essais courts; aucun point du trajet
    # n'est perdu sur la nouvelle grille des longs trajets.
    if pas_profil is None and (mode == "transitoire" or t[-1] <= 60):
        t_sim = np.union1d(t, np.linspace(t[0], t[-1], 3001))
    else:
        if pas_profil is None:
            pas_profil = 1.0
        if not np.isfinite(pas_profil) or pas_profil <= 0:
            raise ValueError("pas_profil doit etre positif et fini.")
        morceaux = [np.linspace(a, b, max(1, math.ceil((b-a)/pas_profil)),
                                  endpoint=False)
                    for a, b in zip(t[:-1], t[1:])]
        t_sim = np.concatenate(morceaux + [t[-1:]])

    P_sim = np.interp(t_sim, t, P)

    Omega = np.cbrt(P_sim / k_Q)

    dOmega = np.gradient(Omega, t_sim)

    C_ff = J*dOmega + f*Omega + k_Q*Omega**2

    print("consigne construite")

    # ==========================================
    # 4. Transmission des courbes
    # ==========================================
    print("Transmission consigne")
    Omega_ref = np.column_stack((t_sim, Omega))
    Couple_ff = np.column_stack((t_sim, C_ff))

    eng.workspace["Omega_ref"] = matlab.double(
        Omega_ref.tolist()
    )

    eng.workspace["Couple_ff"] = matlab.double(
        Couple_ff.tolist()
    )
    print("consigne transmise.")

    # ==========================================
    # 5. Simulation
    # ==========================================

    print("Simulation en cours...")

    if mode == "transitoire":
        modele = "PAC_DC_boost"
        eng.load_system(modele, nargout=0)
        tau_min = min(parametres["tau_filtre"], parametres["T_s"],
                      parametres["tau_pac"])
        T_s = parametres["T_s"]
        N = 2 * math.ceil(5 * T_s / tau_min)
        dt_sim = T_s / N
        eng.set_param(modele, "SolverType", "Fixed-step", "FixedStep", str(dt_sim),
                      "StopTime", str(t[-1]), nargout=0)
    else:
        modele = "PAC_DC_reduit"
        if not (dossier / (modele + ".slx")).is_file():
            raise FileNotFoundError("Executer construire_modele_reduit dans MATLAB d'abord.")
        eng.load_system(modele, nargout=0)
        dt_sim = np.nan  # pas variable, pas de dt unique
        eng.set_param(modele, "SolverType", "Variable-step", "Solver", "ode15s",
                      "MaxStep", str(pas_max_reduit),
                      "RelTol", str(rel_tol_reduit), "AbsTol", str(abs_tol_reduit),
                      "StopTime", str(t[-1]), nargout=0)
    debut_sim = perf_counter()
    eng.eval(f"out = sim('{modele}');", nargout=0)
    temps_simulink = perf_counter() - debut_sim

    if mode == "long_trajet":
        ts, statut = recuperer_signal(eng, "statut")
        statut = np.atleast_1d(statut)
        mauvais = np.flatnonzero(statut != 0)
        if mauvais.size:
            j = mauvais[0]
            raisons = {1: "SoC hors limites", 2: "batterie ou bilan bus non faisable",
                       3: "couple/tension moteur incompatibles", 4: "boost hors rapport cyclique",
                       5: "etat physique hors domaine"}
            code = int(statut[j])
            raise RuntimeError(f"Trajet non faisable a t={ts[j]:.6g} s : "
                               f"{raisons.get(code, code)}. Ne pas exploiter les bilans incomplets.")
        if len(ts) == 0 or not np.isclose(ts[-1], t[-1], rtol=0, atol=1e-6):
            raise RuntimeError("Simulation reduite arretee avant la fin du trajet.")

    print("Simulation terminee.")
    print("Recuperation des courbes...")


    # ==========================================
    # 6. Recuperation des courbes
    # ==========================================

    resultats = {}

    signaux = [
        "P_pac", "U_pac", "I_pac",
        "P_bat", "U_bat", "I_bat",
        "SoC"
    ]

    for nom in signaux:

        temps, valeurs = recuperer_signal(eng, nom)

        resultats["t_" + nom] = temps
        resultats[nom] = valeurs


    if mode == "long_trajet":
        for nom in ("I_m", "U_m", "P_m", "C_m", "C_dem", "alpha_m", "P_prop", "duty_boost"):
            temps, valeurs = recuperer_signal(eng, nom)
            resultats["t_" + nom] = temps
            resultats[nom] = valeurs

    # Recuperation des vitesses depuis le Mux

    t_vitesse, vitesses = recuperer_signal(eng, "Vitesses")

    if len(t_vitesse) < 2 or not np.isclose(t_vitesse[-1], t[-1], rtol=0, atol=1e-6):
        raise RuntimeError("Simulation incomplète : aucun bilan exploitable.")
    resultats["t_vitesse"] = t_vitesse
    resultats["Omega_ref"] = vitesses[:, 0]
    resultats["Omega_mes"] = vitesses[:, 1]
    
    # Calcul de la courbe d'erreur d'asservissement

    resultats["erreur"] = (
        resultats["Omega_ref"] - resultats["Omega_mes"]
    )


    # --------------------------------------
    # 8. Calcul des energies
    # --------------------------------------

    P_pac = resultats["P_pac"]
    t_pac = resultats["t_P_pac"]

    P_bat = resultats["P_bat"]
    t_bat = resultats["t_P_bat"]

    resultats["E_pac"] = trapezoid(
        P_pac, t_pac
    )

    resultats["E_bat_decharge"] = trapezoid(
        np.maximum(P_bat, 0), t_bat
    )

    resultats["E_bat_charge"] = trapezoid(
        np.maximum(-P_bat, 0), t_bat
    )

    resultats["E_bat_net"] = (
        resultats["E_bat_decharge"]
        - resultats["E_bat_charge"] 
    )
    # Energie electrique nette fournie par les deux sources (J)

    resultats["E_totale"] = (
        resultats["E_pac"]
        + resultats["E_bat_net"]
    )

    # --------------------------------------
    # 9. Indicateurs de dimensionnement
    # --------------------------------------

    # Puissances maximales (W)

    resultats["P_pac_max"] = np.max(P_pac)

    resultats["P_bat_decharge_max"] = np.max(
        np.maximum(P_bat, 0)
    )

    resultats["P_bat_charge_max"] = np.max(
        np.maximum(-P_bat, 0)
    )


    # Courants maximaux en valeur absolue (A)

    resultats["I_pac_max"] = np.max(
        np.abs(resultats["I_pac"])
    )

    resultats["I_bat_max"] = np.max(
        np.abs(resultats["I_bat"])
    )


    # Indicateurs relatifs a l'etat de charge

    SoC = resultats["SoC"]

    resultats["SoC_initial"] = SoC[0]
    resultats["SoC_final"] = SoC[-1]

    resultats["SoC_min"] = np.min(SoC)
    resultats["SoC_max"] = np.max(SoC)

    resultats["Delta_SoC"] = SoC[-1] - SoC[0]

    resultats["Amplitude_SoC"] = (
        np.max(SoC) - np.min(SoC)
    )


    # Verification du respect des limites de SoC

    resultats["SoC_valide"] = bool(
        np.min(SoC) >= parametres["SoC_min"]
        and np.max(SoC) <= parametres["SoC_max"]
    ) 

    # --------------------------------------
    # 10. Validation de l'asservissement
    # --------------------------------------

    erreur = resultats["erreur"]

    duree = t_vitesse[-1] - t_vitesse[0]


    # Erreur maximale en valeur absolue (rad/s)

    resultats["erreur_max"] = np.max(
        np.abs(erreur)
    )


    # Erreur absolue moyenne (rad/s)

    resultats["erreur_moyenne"] = (
        trapezoid(np.abs(erreur), t_vitesse)
        / duree
    )


    # Erreur quadratique moyenne RMS (rad/s)

    resultats["erreur_RMS"] = np.sqrt(
        trapezoid(erreur**2, t_vitesse)
        / duree
    )


    # Erreur RMS normalisee par la consigne maximale (%)

    Omega_max = np.max(
        np.abs(resultats["Omega_ref"])
    )

    if Omega_max > 0:

        resultats["erreur_relative"] = (
            100 * resultats["erreur_RMS"] / Omega_max
        )

    else:

        resultats["erreur_relative"] = np.nan


    # --------------------------------------
    # 11. Conservation des consignes
    # --------------------------------------

    resultats["t_consigne"] = t_sim
    resultats["P_consigne"] = P_sim
    resultats["Omega_ref_python"] = Omega
    resultats["Couple_ff"] = C_ff
    resultats["dt_sim"] = dt_sim

    # Energie propulsive effectivement fournie, distincte de la consigne.
    if mode == "long_trajet":
        # Les compteurs sont integres par le solveur : plus fiables que
        # les trapezes sur une grille de sortie a pas variable.
        _, etats = recuperer_signal(eng, "Etats_reduits")
        if etats.ndim != 2 or etats.shape[1] != 13:
            if etats.ndim == 2 and etats.shape[0] == 13:
                etats = etats.T
            else:
                raise RuntimeError(f"Format inattendu Etats_reduits : {etats.shape}")
        fin = etats[-1]
        (resultats["E_pac"], resultats["E_bat_decharge"],
         resultats["E_bat_charge"], resultats["E_prop"],
         int_abs, int_carre) = fin[4:10]
        resultats["E_bat_net"] = resultats["E_bat_decharge"] - resultats["E_bat_charge"]
        resultats["E_totale"] = resultats["E_pac"] + resultats["E_bat_net"]
        resultats["erreur_moyenne"] = int_abs / duree
        resultats["erreur_RMS"] = np.sqrt(max(int_carre, 0) / duree)
        resultats["erreur_relative"] = (100 * resultats["erreur_RMS"] / Omega_max
                                         if Omega_max > 0 else np.nan)
        (resultats["E_frottement"], resultats["E_joule_m"],
         resultats["E_joule_bat"]) = fin[10:13]
        delta_cinetique = 0.5 * J * (etats[-1, 0]**2 - etats[0, 0]**2)
        resultats["Delta_E_cinetique"] = delta_cinetique
        resultats["residu_energie"] = (resultats["E_totale"] - resultats["E_prop"]
                                      - resultats["E_frottement"] - resultats["E_joule_m"]
                                      - delta_cinetique)
        s0, sf = etats[0, 2], etats[-1, 2]
        delta_chimique = 3600 * parametres["Q_Ah"] * (
            parametres["kappa_1"]*(s0-sf) + 0.5*parametres["kappa_2"]*(s0**2-sf**2))
        resultats["residu_energie_bat"] = (delta_chimique - resultats["E_bat_net"]
                                          - resultats["E_joule_bat"])
        resultats["dt_max_sim"] = pas_max_reduit
        # Tolerance uniquement pour le bruit numerique de bord.
        resultats["SoC_valide"] = bool(resultats["SoC_min"] >= parametres["SoC_min"]-1e-7
                                      and resultats["SoC_max"] <= parametres["SoC_max"]+1e-7)
    else:
        resultats["E_prop"] = trapezoid(k_Q * resultats["Omega_mes"]**3, t_vitesse)
        resultats["dt_max_sim"] = dt_sim
    resultats["E_prop_consigne"] = trapezoid(P_sim, t_sim)
    resultats["mode"] = mode
    resultats["temps_simulink"] = temps_simulink
    resultats["temps_calcul"] = perf_counter() - debut
    return resultats