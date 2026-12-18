

# ============================================================
# CHOIX DE COMMANDE
# ============================================================

commande = {
    "Omega_n": 100,       # Consigne de vitesse nominale (rad/s)
    "epsilon": 0.05,      # Erreur relative tolérée avant saturation du couple
                          # (entre 2 et 5 % généralement)

    "T_s": 50e-6,         # Période d'échantillonnage MLI (s)
    "tau_filtre": 40e-6,  # Temps caractéristique de réponse du filtre (s)

    "w_c": 4570,          # Pulsation de coupure du PI DC (rad/s)
                          # À déterminer en fonction de la marge de phase choisie :
                          # MP = 90° - w_c*1.5*T_s*(180/pi) - arctan(tau_filtre*w_c)
                          # avec arctan exprimé en degrés

    "w_cc": 4570,         # Pulsation de coupure du PI de courant moteur (rad/s)
                          # Même méthode de calcul de la marge de phase

    "wc_Om2": 2141        # Pulsation limite de la boucle de vitesse (rad/s)
                          # À partir de :
                          # MP = 90° - (arctan(wc_Om2/w_cc) + arctan(tau_filtre*wc_Om2))           
                          # On recommande MP = 60°
}


# ============================================================
# PAC ET CONVERTISSEUR DC BOOST
# ============================================================

pac = {
    "tau_pac": 1,         # Temps caractéristique de réponse de la PAC (s)
    "E_0": 33.2,          # Tension à vide en prolongeant le régime ohmique (V)
    "R_d": 0.06,          # Résistance dynamique de la pile (Ohm)
    "L": 100e-6           # Inductance du convertisseur DC (H)
}


# ============================================================
# CONSTANTES BATTERIE
# ============================================================

batterie = {
    "SoC_0": 0.8,         # State of Charge initial
    "SoC_min": 0.2,       # State of Charge minimal
    "SoC_max": 0.9,       # State of Charge maximal
    "Q_Ah": 100,          # Capacité de la batterie (Ah)

    "kappa_1": 42,        # Coefficient de la tension à vide (V)
    "kappa_2": 12,        # Coefficient de dépendance au SoC (V)
                          # U_oc = kappa_1 + kappa_2*SoC

    "R_0": 15e-3         # Résistance batterie dans le domaine ohmique (Ohm)
}


# ============================================================
# CONSTANTES MOTEUR ET SYSTEME MECANIQUE
# ============================================================

moteur = {
    "J": 0.1,             # Moment d'inertie de la chaîne mécanique
                          # ramené sur l'arbre moteur (kg.m²)

    "f": 0.01,            # Coefficient de frottement visqueux
                          # ramené sur l'arbre moteur (N.m.s/rad)

    "C_max": 30,          # Couple maximal que peut fournir le moteur (N.m)
    "C_n": 8.8,           # Couple nominal lors du fonctionnement nominal (N.m)
    "k": 0.27,            # Constante de couple (N.m/A)
    "L_m": 0.5e-3,        # Inductance rotor (H)
    "R_m": 0.05           # Résistance rotor (Ohm)
}


# ============================================================
# REGROUPEMENT DES PARAMETRES POUR TRANSMISSION A MATLAB
# ============================================================

parametres = {
    **commande,
    **pac,
    **batterie,
    **moteur
}



# ============================================================
# OPTIONS DU MODE LONG TRAJET
# ============================================================
# Inf = limite constructeur inconnue. Le modele applique encore
# ses limites mathematiques; renseigner les vraies limites avant dimensionnement.
parametres.update({
    "I_pac_lim": float("inf"),          # A, courant PAC maximal reel
    "I_bat_decharge_lim": float("inf"), # A, courant batterie max en decharge
    "I_bat_charge_lim": float("inf"),   # A, module du courant max en charge
    "antiwindup_reduit": 1,             # 0 pour comparer au PI original
    "T_aw": 0.1,                       # s, temps du back-calculation
})
