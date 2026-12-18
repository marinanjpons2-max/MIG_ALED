"""
Masse ajoutée -> nouvelle géométrie de carène.
Première brique de la boucle « masse -> tirant d'eau -> résistance -> puissance -> hydrogène -> masse ».

    geo_new = nouvelle_geometrie(masse_kg, geo)

geo est le dictionnaire des arguments de Boatgeo (comme dans bateaux_test.BATEAUX).
Le bateau reste à flot : la masse ajoutée déplace un volume de carène dV = masse / rho
(Archimède). Ce volume est réparti, selon partage = (s_T, s_L, s_B), entre

    tirant d'eau  enfoncement parallèle, bords verticaux à la flottaison (H)
                  dT = s_T dV / A_wp          A_wp = C_WP L B (surface de flottaison)
    longueur      tronçon cylindrique inséré au milieu, à tirant d'eau constant
                  dL = s_L dV / (C_M B T)
    largeur       dilatation transversale (toutes les largeurs x (1 + dB/B))
                  dB = s_B dV B / volume

Les trois étapes sont faites dans cet ordre, chacune sur la carène modifiée par la
précédente : le volume final vaut exactement volume + dV.

Unités SI (kg, m, m², m³) ; lcb en % de L, positif vers l'avant.
"""

from resistance_geo import Boatgeo


def nouvelle_geometrie(masse_kg, geo, partage=(1.0, 0.0, 0.0)):
    """Dictionnaire geo du bateau portant masse_kg [kg] de plus (négatif : masse retirée).

    masse_kg  masse ajoutée [kg]
    geo       arguments de Boatgeo (le dictionnaire passé n'est pas modifié)
    partage   (s_T, s_L, s_B) >= 0 : parts du volume ajouté prises par le tirant d'eau,
              la longueur et la largeur ; ramenées à une somme de 1. Défaut : tout en tirant d'eau.

    En plus de L, B, T_A, T_F et volume, le résultat met à jour :
      C_M, C_WP  toujours écrits, même s'ils étaient estimés par Boatgeo (sinon Boatgeo les
                 ré-estimerait à partir du nouveau C_B) ;
                 tirant d'eau : C_M  = (C_M T + dT) / (T + dT)   (tranche rectangulaire B x dT)
                 longueur     : C_WP = (C_WP L + dL) / (L + dL)  (flottaison pleine largeur sur dL)
      lcb        longueur : moment du volume par rapport au milieu conservé (tronçon centré au milieu)
      A_BT, A_T  largeur : x (1 + dB/B)
      S, i_E     retirés s'ils étaient donnés : Boatgeo les recalcule pour la nouvelle carène

    (H) assiette inchangée (T_A et T_F varient de dT) ; lcb, A_BT, A_T et h_B inchangés quand
    seul le tirant d'eau change ; appendices inchangés. Les bords verticaux ne sont plus
    une bonne hypothèse au-delà de |dT|/T ~ 0,3.
    """
    s = [float(x) for x in partage]
    if len(s) != 3 or min(s) < 0 or sum(s) == 0:
        raise ValueError(f"partage = {partage} : il faut 3 parts positives ou nulles, de somme non nulle")
    s_T, s_L, s_B = (x / sum(s) for x in s)

    boatgeo = Boatgeo(**geo)
    dV = masse_kg / boatgeo.rho
    if boatgeo.volume + dV <= 0:
        raise ValueError(f"masse retirée ({-masse_kg / 1e3:.1f} t) supérieure au déplacement ({boatgeo.rho * boatgeo.volume / 1e3:.1f} t)")
    L, B, T, V = boatgeo.L, boatgeo.B, boatgeo.T, boatgeo.volume
    C_M, C_WP, lcb = boatgeo.C_M, boatgeo.C_WP, boatgeo.lcb

    # 1. Tirant d'eau : bords verticaux, la flottaison ne change pas
    dT = s_T * dV / (C_WP * L * B)
    if min(boatgeo.T_A, boatgeo.T_F) + dT <= 0 or C_M * T + dT <= 0:
        raise ValueError(f"masse retirée trop grande : dT = {dT:.3f} m pour T = {T:.3f} m")
    C_M = (C_M * T + dT) / (T + dT)
    T += dT
    V += s_T * dV

    # 2. Longueur : tronçon de section C_M B T inséré au milieu
    dL = s_L * dV / (C_M * B * T)
    if L + dL <= 0:
        raise ValueError(f"masse retirée trop grande : dL = {dL:.3f} m pour L = {L:.3f} m")
    lcb = lcb * L * V / ((L + dL) * (V + s_L * dV))
    C_WP = (C_WP * L + dL) / (L + dL)
    L += dL
    V += s_L * dV

    # 3. Largeur : dilatation transversale, coefficients de forme inchangés
    dB = s_B * dV * B / V
    if B + dB <= 0:
        raise ValueError(f"masse retirée trop grande : dB = {dB:.3f} m pour B = {B:.3f} m")
    facteur_B = (B + dB) / B
    B += dB
    V += s_B * dV

    nouv = {k: v for k, v in geo.items() if k not in ("S", "i_E")}
    nouv.update(L=L, B=B, T_A=boatgeo.T_A + dT, T_F=boatgeo.T_F + dT, volume=V, lcb=lcb, C_M=C_M, C_WP=C_WP)
    for k in ("A_BT", "A_T"):
        if k in geo:
            nouv[k] = geo[k] * facteur_B
    if "appendages" in geo:
        nouv["appendages"] = list(geo["appendages"])
    return nouv


