# MIG ALEF — Architecture et reprise du code

**Version 18.2 · Décembre 2026 · Guide développeur**

Ce document décrit l’organisation du projet, le rôle des fichiers Python, les interfaces entre modules, les unités et les conventions de calcul. Pour lancer une étude, voir [MODE_D_EMPLOI.md](MODE_D_EMPLOI.md). Les noms de clés historiques sont maintenus pour compatibilité.

## 1. Vue d'ensemble

Le projet est organisé en quatre couches : interface Streamlit, adaptation des entrées/sorties, calcul physique, calcul ACV et économique. Les moteurs de calcul sont indépendants de Streamlit ; ils peuvent être appelés depuis les tests Python.

```text
Interface/
├── code python/                 modules scientifiques et UI
│   └── dynamique_pac/          scripts Stan, raccord, paramètres maritimes
│       └── modeles_matlab/      deux .slx, dynamique_reduite.m et untitled2.m
├── data/                       références navires, composants, prix, ACV
├── analyse_sensibilite/        bilans historiques, script de recalcul et figures
├── profil_vitesse_reference/   profils AIS par identifiant de navire
├── Vitesses/                   profil aléatoire de secours
├── Results/                    rapports ACV HTML générés
├── historique_prix_V9/         archives des anciens prix et scripts
├── .streamlit/config.toml      thème visuel
├── requirements.txt           dépendances
├── test_*.py                   tests indépendants de Streamlit
├── MODE_D_EMPLOI.md
└── ARCHITECTURE_CODE.md
```

### Chaîne d’exécution (mode sans MATLAB)

Le schéma ci-dessous décrit uniquement la branche historique. Pour le moteur MATLAB par défaut et la page 4, voir §9 « Simulation dynamique PAC – batterie ».

```text
app.py
  ├─ page_parametres.afficher()
  │    ├─ parametres.py ← data/*.csv et profils CSV
  │    ├─ interface.py ← data/resultats_acv.json (mix et blocs)
  │    └─ liens.dimensionner_etude(navire, scenario)
  │         └─ sorties.main(geo, prop, t, v, ...)
  │              ├─ chaine_puissance → resistance_geo / resistance_prop
  │              └─ faisabilite_convergence
  │                   ├─ chaine_puissance → résistance / propulsion
  │                   ├─ dimensionnement_pile.p_moyg
  │                   ├─ dimensionnement_batterie.batterie
  │                   ├─ ratio_pile_batterie → consommation.debit_h2
  │                   └─ faisabilite_masse_tirant → resistance_geo
  │                 ↖ boucle masse / tirant / puissance ↙
  │         └─ faisabilite_volumique.comparaison_propulsive / alertes_propulsives
  │
  │    └─ liens.calculer_etude(navire, scenario, navir_H2)
  │         ├─ liens.coef → interface.ACV → Results/*.html
  │         ├─ LCC.calculer_flux_etude (H et F)
  │         │    ├─ CalculateurLCC (prix de production H2)
  │         │    ├─ maintenance.py
  │         │    └─ parametres.py (prix et facteur de charge)
  │         ├─ abattage.calcul_hydrogene / calcul_diesel
  │         └─ liens.cout_abattement
  │
  └─ page_resultats.afficher_resultats()
       ├─ lit les dictionnaires de session
       ├─ faisabilite_volumique.comparaison_volumes
       └─ tableaux, graphiques et rapport HTML
```

Les scripts de génération des prix ne font pas partie de cette chaîne à l'exécution : ils produisent les CSV en amont. L'interface ne lance pas OpenLCA et ne recalcule pas les inventaires.

## 2. Rôle de chaque fichier Python

### Interface et orchestration

| Fichier | Responsabilité | Entrée / sortie principale |
|---|---|---|
| `app.py` | Point d'entrée Streamlit, navigation, thème, présentation et téléchargement du guide | Sélection de page ; appelle les pages de paramétrage, résultats et simulation dynamique |
| `page_parametres.py` | Formulaires, préremplissage, validation, profil et prix, gestion de la session | Construit `navire`, `scenario` ; lance dimensionnement et étude |
| `page_resultats.py` | Restitution de résultats déjà calculés, sans relancer l'étude | `resultats`, `navir_H2` ; volumes, graphes et HTML |
| `parametres.py` | Lectures CSV, normalisation numérique et des clés, diagnostics de profil, prix, CF et volume | `references_navires`, `references_scenarios`, `lire_profil`, `prix_reference`, `lire_prix_electrique`, `prix_annuel`, `facteur_charge_production` |
| `liens.py` | Contrat entre interface et physique, puis orchestration ACV/LCC/abattement | `dimensionner_etude`, `calculer_etude`, `coef`, `cout_abattement` |
| `sorties.py` | API du dimensionnement comparé ; contrôle de géométrie et conversion SI vers sorties économiques | `main(geo, prop, t, v, ...)` → dictionnaire `navir_H2` |

### Physique et dimensionnement

| Fichier | Responsabilité | Appel actif |
|---|---|---|
| `resistance_geo.py` | Classe `Boatgeo`, résistance Holtrop-Mennen, coefficients de forme, Froude/Reynolds, frottement, vagues, bulbe, appendices, tableau arrière | `P_E(V)=R_total(V)*V` |
| `resistance_prop.py` | Classe `Boatprop`, interaction carène/hélice et pertes de la chaîne de propulsion | `from_boatgeo`, `p_moteur_diesel`, `p_dc` |
| `chaine_puissance.py` | Transforme chaque vitesse en puissance mécanique ou DC ; facteur 1,1 sur la demande DC tabulée | `puissance_moteur_diesel_tab`, `puissance_tot_tab` |
| `dimensionnement_pile.py` | Stratégies de lissage de puissance (moyenne, passe-bas, Fourier, pente limitée, etc.) | `p_moyg` est le seul filtre sélectionné dans la chaîne actuelle |
| `dimensionnement_batterie.py` | Intègre le déficit/surplus électrique ; calcule besoins de puissance et d'énergie, capacité utile/nominale | `batterie` ; le calcul principal retient `E_u` majorée |
| `ratio_pile_batterie.py` | Bilan idéal par intervalle, écrêtage de la pile si batterie pleine, SoC final, énergie à quai et H₂ réellement consommé | `ratio_pile_batterie` → dictionnaire bilan |
| `consommation.py` | Loi polynomiale de rendement pile et débit massique H₂ ; PCI interne 120,2 MJ/kg | `eta_sys`, `debit_h2` ; fonction `hydrogene` également disponible |
| `faisabilite_masse_tirant.py` | Ajuste géométrie/volume immergé pour une variation de masse | `nouvelle_geometrie` |
| `faisabilite_convergence.py` | Boucle couplée de masse, géométrie, demande et dimensionnement H₂ | `dimensionner_hydrogene`, `puissance_bateau_hydrogene_convergence` |
| `faisabilite_volumique.py` | Bilan indicatif des masses et volumes des appareils propulsifs, seuils et comparaison géométrique | `bilan_equipements`, `comparaison_propulsive`, `alertes_propulsives` (via `liens.dimensionner_etude`), `comparaison_volumes` (page 3) |

### Environnement, économie et scripts annexes

| Fichier | Responsabilité | Statut |
|---|---|---|
| `interface.py` | Charge le JSON OpenLCA, sélectionne les blocs, somme les impacts pondérés, génère le rapport HTML | Actif ; malgré son nom, ce n'est pas l'interface Streamlit |
| `LCC.py` | Construction des composants, CAPEX, prix H₂, OPEX et remplacements annuels | Actif via `calculer_flux_etude` et `CalculateurLCC.calculer_prix_h2_par_kwh` |
| `maintenance.py` | Coûts d'intervention, annualisation et fonctions de régression | Actif pour coûts ; régressions non recalculées à chaque étude |
| `abattage.py` | Actualisation des flux financiers déjà construits par LCC | Actif via `actualiser_flux`, `calcul_diesel`, `calcul_hydrogene` ; ratio final dans `liens.py` |
| `scenarios_energie.py` | Trajectoires annuelles de CAPEX, prix électriques, coefficient de surplus et décotes | Appelé par le paramétrage, le LCC et le générateur de tarifs |
| `generer_prix_electricite.py` | Transforme les CSV de proposition en CSV actifs, 15 tarifs H₂ et 3 contrats quai | Hors exécution ; régénération volontaire |
| `prix_elec_hydro 1.py` | Lance `generer_hydro` | Script de compatibilité |
| `prix_elec_quai 1.py` | Lance `generer_quai` | Script de compatibilité |
| `prix_MGO.py` | Régression du MGO sur Brent, hypothèses Brent/CO₂, pénalités FuelEU, export de prix | Générateur hors exécution |
| `d#U00e9finir_navire.py` | Ancien dictionnaire `DEFAULTS` de catégories et paramètres économiques | Hérité, non importé par la chaîne active ; nom encodé conservé |

`LCC.py` contient aussi des méthodes anciennes de CAPEX annualisé, OPEX avec rendement global et filières grise/bleue. Elles ne sont pas la chaîne LCC actuelle. `abattage.py` contient `calcul_diesel_ancien` et un chemin de compatibilité H₂ pour des flux anciens. Ne pas les utiliser en parallèle avec `calculer_flux_etude` : risque de double rendement ou double CAPEX. Les anciens scripts électriques et leur classeur sont archivés dans `historique_prix_V9/` et ne sont pas lus par l'application.

## 3. Contrats de données

### Entrées et session

`page_parametres` utilise `st.session_state` : `brouillon_etude` pour les valeurs des widgets, `generation_etude` pour les réinitialisations, `navire`, `scenario`, `etude_validee`, `navir_H2` et `resultats`. Les sélections possèdent des clés distinctes ; les dictionnaires d'entrée sont copiés. Ne pas modifier les CSV depuis un widget. Toute évolution des entrées invalide les résultats. Les dictionnaires de contrôle sont disponibles à l'écran.

`afficher()` regroupe les widgets dans quatre conteneurs Streamlit (bateau, évolution technologique, ACV, énergie) et réutilise la fonction locale `afficher_composant()` pour les caractéristiques. Les sous-sections utilisent des `expander` non imbriqués. Les niveaux de batterie et de pile correspondent aux clés du CSV. `scenario['evolution_reservoir_H']` indique le niveau choisi (`'-'`, `''`, `'+'`) ; `scenario['choix_stockage']` et la clé `scenario['composants']['Réservoir H2 liquide']` désignent la ligne de référence du réservoir. Les trois niveaux de réservoir utilisent la référence existante, avec clés de widgets séparées pour personnaliser chacun. Cette clé est descriptive ; seules les caractéristiques saisies alimentent les moteurs de calcul.

| Clé | Contenu / unité |
|---|---|
| `navire['geo']` | Arguments de `Boatgeo`, en SI, lcb en % de L |
| `navire['prop']` | `P_n` en W pour `Boatprop` |
| `navire['t'], ['v']` | Listes temps en s, vitesse en m/s |
| `navire['T_vie'], ['t_util']` | Années, heures/an |
| `navire['v_tot'], ['m_vol']` | m³, kg/m³ |
| `navire['duree_trajet']` | h, calculée depuis les instants |
| `navire['marge_secu'], ['marge_batterie']` | Fractions et non pourcentages |
| `navire['fenetre_lissage_s']` | Fenêtre de moyenne glissante (secondes, utilisée en mode historique) |
| `scenario['composants']` | Sous-dictionnaires de lignes du CSV par nom de composant |
| `scenario['choix_batterie'], ['choix_pile'], ['choix_moteur_thermique']` | Noms des lignes utilisées |
| `scenario['taille'], ['scenario_acv']` | 1 gros/2 petit ; mix 1 à 5 |
| `scenario['prix_elec_hydro'], ['prix_elec_quai'], ['prix_mgo']` | Dictionnaires année → prix, €/kWh pour électricité et €/MWh pour fioul |
| `scenario['taux_actualisation'], ['annee_mise_service']` | Fraction, année civile |
| `scenario['capex_electrolyseur_kw'], ['capex_electrolyseur_2050_kw'], ['vie_usine'], ['maintenance_electrolyseur_fraction']` | €/kW 2027 et 2050, ans, fraction/an |
| `scenario['taux_financement_h2']` | Coût réel du capital industriel (fraction/an, défaut 0,05), indépendant de l’actualisation du navire |
| `scenario['coefficient_surplus_prix'], ['decotes_prix'], ['scenario_decote']` | Coefficient multiplicatif, dictionnaire filière → fractions 2025/2050, libellé de choix ; uniquement tarifs automatiques S3–S5 |
| `scenario['cf_*'], ['part_surplus_*'], ['facteur_charge']` | Fractions de production ; CF effectif calculé |
| `scenario['part_mgo'], ['rendement']` | Champs internes historiques non éditables ; part MGO fixée à 0, rendement de référence non réappliqué |

Les clés `cout_uni_reservoir_H/F` sont en €/m³ ; les clés dérivées `_kwh` sont en €/kWh PCI. Les coûts de pile/batterie/moteurs sont extraits des colonnes explicites. `coefficient_hydrogene` vaut 1 ; le bilan physique fournit déjà la consommation corrigée. `recharge_quai_provisoire` est historique et ne pilote pas le bilan.

### Sorties physiques : `navir_H2`

| Clé | Signification |
|---|---|
| `Pmoy_H`, `Pmoy_F` | Puissances moyennes chimiques en kW (PCI), pas puissance mécanique |
| `Pmoy_mecanique_H/F` | Puissances moyennes mécaniques en kW |
| `Kwpile_Paul`, `Kwhbatterie_Paul` | Puissance de pile (kW), capacité utile majorée en mode historique ou nominale en mode MATLAB (kWh) |
| `Puissance moteur hydrogène [kW]`, `Puissance moteur diesel [kW]` | Puissances mécaniques maximales en mode historique ; puissance installée H₂ en MATLAB (kW) |
| `kg_réservoir_H_Paul`, `kg_réservoir_F_Paul` | Masse stockable de carburant (kg), marge comprise, pas masse du réservoir |
| `masse_stockage_H_kg`, `masse_stockage_F_kg` | Masse du réservoir seul, calculée par ratio |
| `Masse d'hydrogène consommée (kg)`, `masse_fioul_consommee_kg` | Masses effectivement consommées par trajet |
| `V_tot_Paul`, `geo_H` | Volume total approximatif et géométrie finale H₂ |
| `bilan_pile_batterie` | Énergies kWh, SoC et parts nettes, masse H₂ en kg |
| `convergence`, `historique_delta_m_kg`, `avertissements` | Contrôles de validité et historique de boucle |
| `comparaison_propulsive` | Détail et totaux des masses/volumes F et H, facteurs H/F ; ajoutés par `liens.dimensionner_etude` après `sorties.main` |
| Autres clés W/Wh/J | Sorties historiques conservées ; lire l'unité dans le nom |

### Sorties globales : `resultats`

`acv` contient `impacts_H`, `impacts_F`, `tonne_co2_evitee`, `rapport`, `nom_comparaison`. `COEFFICIENTSH/F` sont les multiplicateurs d'inventaires. `resultats_LCC` contient `H` et `F` avec `flux` annuels, `remplacements`, `capex_initial`, `capex_annuel`, `cout_kwh` et avertissements. `actualisation_H/F` décompose les coûts actualisés. `couts_hydrogene`, `couts_fioul` sont les totaux actualisés en euros ; `cout_abattement` est en €/tCO₂eq ou `None`.

## 4. Algorithme physique détaillé

1. `sorties.main` vérifie le profil et calcule les puissances mécaniques fioul sur la géométrie initiale. `Boatgeo` fournit R_total, puis P_E ; `Boatprop` convertit en puissance arbre P_B ou bus DC. Intégrer P_B(t) par trapèzes et diviser une seule fois par le rendement thermique (40 % par défaut), puis convertir J en kWh et kWh en kg de fioul via PCI = 12 kWh/kg.
2. Pour l'hydrogène, `dimensionner_hydrogene` calcule le bus DC (avec facteur 1,1), puis une moyenne glissante causale arithmétique `p_moyg` sur une fenêtre d'au moins le pas médian. Puissance nominale de pile = maximum de cette consigne. Différence bus − pile = demande batterie. Capacité = E_u × (1 + marge batterie). La fenêtre est transmise par `navire['fenetre_lissage_s']` à `liens.dimensionner_etude`, puis `sorties.main` impose `max(fenetre, median(diff(t)))`. `p_moyg` moyenne arithmétiquement les points de la fenêtre causale [t − fenêtre, t] ; elle ne pondère pas par la durée des intervalles. Une fenêtre trop courte tend à annuler la demande batterie ; une fenêtre trop longue augmente le retard de la pile et peut augmenter la capacité nécessaire et la masse. Le réglage est à adapter au pas de mesure et à la dynamique du navire (voir §3 du mode d'emploi). En MATLAB, `dimensionner_hydrogene` délègue le calcul à `dynamique_pac.raccord.bilan_navire` sans lissage historique.
3. `ratio_pile_batterie` utilise les puissances moyennes par intervalle (W → kW) et Δt (s → h). Batterie pleine au début, charge/décharge idéale, production pile écrêtée si excédent non stockable. Si demande non satisfaite, erreur. Énergie à quai = déficit d'énergie final par rapport au départ. Vérifier `E_pile + E_quai = E_bus`. `consommation.debit_h2` convertit la puissance réellement délivrée par la pile en kg/s via la loi de rendement ; intégration sur chaque intervalle. L'ACV et le LCC ne réappliquent pas de rendement.
4. Boucle de masse : comparer la masse du système H₂ (carburant avec marge, réservoir, pile, batterie) à la masse du carburant fioul et du réservoir initiaux. La différence est appliquée **à la géométrie fioul de départ à chaque itération**, pas cumulée. `nouvelle_geometrie` ajuste essentiellement le tirant d'eau (partage 1,0,0). Recalculer les puissances et les masses sur cette géométrie ; convergence si le résidu de masse ≤ 0,01 % du déplacement initial, 20 itérations maximum. Le tirant ne doit pas atteindre la hauteur de coque. La différence de masse des moteurs et auxiliaires/cargaison est exclue.
5. Renvoi des grandeurs en kW/kWh/kg. Le volume total H₂ est recalculé. Après `sorties.main`, `liens.dimensionner_etude` appelle `comparaison_propulsive(scenario, dim)`, qui utilise les capacités dimensionnées dans les deux modes et les spécificités choisies dans les composants. Masses = carburant stockable (marge comprise) + réservoir sec (`masse_stockage_F/H_kg`) + moteur(s) + PAC et batterie côté H₂. Volumes = volume minimal de liquide (kg/900 pour F, kg/70,8 pour H₂) + moteur(s) + PAC et batterie côté H₂, sans volume externe de l'enveloppe du réservoir ni auxiliaires. Les moteurs sont pris en compte dans l'indicateur de masse propulsive, hors boucle du point 4. `alertes_propulsives` enrichit `dim['avertissements']` si masse_H/masse_F ≥ `SEUIL_MASSE=2` et/ou volume_H/volume_F ≥ `SEUIL_VOLUME=3`. Les seuils sont centralisés dans `faisabilite_volumique.py` ; chaque rapport est indépendant. Alertes non bloquantes, affichées sur les pages 2 et 3 ; la page 3 affiche aussi les deux rapports et la masse totale. Une référence nulle donne un rapport non défini. Les seuils d'alerte propulsive sont distincts du calcul de Holtrop. Les erreurs physiques et l'alerte de tirant > 30 % sont contrôlées dans `sorties.py` et la boucle de dimensionnement. Les puissances historiques maximales sont les minima nécessaires au profil ; en MATLAB, les capacités et puissances nominales totales sont utilisées. Aucun résultat n'est une validation d'implantation ou un dimensionnement réglementaire complet.

## 5. ACV : raccordement à OpenLCA

Le JSON est lu à l'import de `interface.py`. Il comporte `scenarios_electricite`, `impacts_hydrogene` (scenario1…5), `impacts_autres_blocs` (fuel_cell, batteriesg/p, moteur se/t, réservoir se/t, bateaux, fioulg/p avec noms exacts du JSON). Chaque impact est un couple `valeur`, `unite`. Le bloc g/p change uniquement pour batterie et fioul. `blocs_comparaison` sélectionne le bon dictionnaire. Redémarrer Streamlit après remplacement du JSON pour éviter les modules déjà chargés.

`liens.coef` construit les coefficients à partir des puissances chimiques P_H/F, durée T en ans et utilisation t_o en h/an. On note H = T*t_o (heures cumulées).

| Bloc | Coefficient appliqué |
|---|---|
| Hydrogène | P_H × H / 33,3 (kg), coefficient H₂ = 1 |
| Fioul | P_F × H × 3,6 (MJ) |
| Pile | kW pile × H / vie pile (h) |
| Batterie | kWh batterie × masse spécifique (kg/kWh) × H / vie batterie (h) |
| Moteur électrique | kW moteur × masse spécifique (kg/kW) × H / vie moteur (h) |
| Moteur thermique | kW moteur × H / (206 kW × vie moteur (h)) |
| Réservoirs | kg de carburant stockable × ratio kg réservoir/kg carburant (8,7 / 0,1 par défaut ; remplacés dans `calculer_etude` par les valeurs de session) |
| Bateau | m_vol × V_tot_Paul / 7,5e6 kg (référence 7 500 tonnes) ; même coefficient pour H et F |

Attention : les coefficients de renouvellement sont fractionnaires (H/vie), pas des nombres entiers d'achats. Si H est inférieur à la durée de vie d'un équipement, son impact peut donc être inférieur à celui d'un achat complet. Le coefficient de coque utilise le volume final H₂ pour les deux alternatives, contrairement au coût de coque qui emploie le volume initial commun. 

`interface.ACV` somme, catégorie par catégorie, coefficient × impact unitaire. Le bloc Climate change est en kgCO₂eq, converti en tonnes pour la différence fioul − H₂. Pas de réévaluation annuelle, pas de recharge à quai dans les impacts, pas de renormalisation des mixes. Le rapport HTML est généré dans Results avec un nom unique. Pour changer le périmètre, modifier OpenLCA et l'export, puis adapter les coefficients et leurs unités ensemble.

## 6. Économie et actualisation

`LCC.calculer_flux_etude` construit les équipements par alternative. CAPEX = prix fixe + prix unitaire × capacité. Les réservoirs utilisent la conversion de masse à capacité chimique (m × PCI) et €/m³ à €/kWh (prix/(rho×PCI)). Pile en kW, batterie en kWh, moteur en kW. Coque initiale commune (300 €/m³) et maintenance coque nulle. Maintenance des moteurs calculée par coefficient €/kW × puissance / intervalle en années ; autres postes en €/intervention / intervalle. Les coûts de maintenance sont comptabilisés pour les postes renseignés. Remplacements embarqués aux dates j×vie_h/t_util, uniquement avant fin de vie ; pas de remplacement à la fin exacte.

Pour chaque année : énergie chimique = P_moy × t_util, prix MGO €/MWh / 1 000, prix H₂ dérivé du prix électrique de l'année. Recharge quai annuelle = E_quai_trajet × t_util / durée trajet. Les coûts d'exploitation sont calculés en fin d'année (fraction finale proratisée). Les coûts de production H₂ sont inclus dans le carburant ; aucun achat d'électrolyseur au CAPEX embarqué. Aucun rendement global réappliqué.

`CalculateurLCC` calcule le CRF = r/(1−(1+r)^(-n)), ou 1/n si r=0, avec r = coût réel du capital de production (5 % par défaut), distinct de i, taux réel d'actualisation du navire (3,2 %). L'électrolyseur produit 8760×CF/56 kg par kW installé et par an. Prix H₂ liquide : `56*p + 56*CAPEX*(CRF+f_maint)/(8760*CF) + 10*p + 2100*(CRF_liq+0.04)/(365*CF)` en €/kg. Prix en €/kWh PCI = prix par kg / 33,3. CAPEX annuel calculé par scenarios_energie.capex_scenario, vie et maintenance électrolyseur variables ; les autres constantes et CF du liquéfacteur restent les hypothèses décrites dans le mode d'emploi. Le modèle ne prend pas en compte de perte massique (1 kg gazeux → 1 kg liquide), ni les impacts de changements de taille d'usine.

`abattage.actualiser_flux` additionne l'achat initial non actualisé, les OPEX actualisés et les remplacements actualisés aux dates exactes. Les remplacements déjà présents dans les totaux annuels sont soustraits de ces derniers avant addition séparée. Le CAPEX équivalent annuel n'est pas additionné. `liens.cout_abattement` divise la différence de coûts actualisés par les tonnes cumulées évitées si elles sont strictement positives.

## 7. Modifier les paramètres et le code

| Besoin | Où intervenir | Contrôle associé |
|---|---|---|
| Valeur de référence navire | `data/donnees_reference.csv` ; `parametres.references_navires` pour clés/alias | Conserver unités et identifiants ; profil de même nom |
| Nouvelle catégorie de navire | CSV, `NOMS_NAVIRE`, profil CSV | Ajouter la géométrie complète, P_n et un test |
| Hypothèses composants | `data/donnees_scenarios.csv` | Conserver les en-têtes ; unités des masses et coûts |
| Nouveau champ modifiable | `page_parametres.py` → `scenario` ou `navire` → `liens.py` → module concerné | Vérifier que la variable affecte le résultat attendu ; ne pas créer un widget décoratif |
| Loi de puissance | `resistance_geo.py`, `resistance_prop.py`, `chaine_puissance.py` | Validation contre courbe puissance-vitesse réelle |
| Gestion hybride | `dimensionnement_pile.py`, `dimensionnement_batterie.py`, `ratio_pile_batterie.py`, `faisabilite_convergence.py` | Énergie, SoC, puissance admissible et convergence |
| Nouvelle ACV | `data/resultats_acv.json`, `interface.py`, `liens.coef` | Unités fonctionnelles, catégories, 2 tailles × 5 mixes |
| Prix annuels | `data/prix_elec_hydro.csv`, `prix_elec_quai.csv`, `prix_mgo.csv` | €/kWh ou €/MWh ; test au-delà de 2050 |
| Régénérer les tarifs | `data/*_proposition.csv` puis `python "code python/generer_prix_electricite.py"` | Écrase les deux CSV électriques actifs ; sauvegarder les modifications manuelles |
| Facteur de charge et prix H₂ | `parametres.facteur_charge_production`, `LCC.CalculateurLCC`, `page_parametres` | CF ∈ ]0,1], cohérence prix/production et impacts |
| Résultats visuels / navigation | `page_resultats.py`, `app.py`, `.streamlit/config.toml` | Ne pas refaire de calcul économique dans l'affichage |

### Trajectoires de prix et de CAPEX

`scenarios_energie.py` est indépendant de Streamlit. Il lit les références numériques de `data/donnees_scenarios.csv` via `parametres.parametre_production`. Les fonctions `jalons_capex`, `capex_annuel`, `capex_scenario` construisent le CAPEX annuel (interpolation géométrique de 2027 à 2050, puis gel ; interpolation linéaire si jalon nul). La clé historique `capex_electrolyseur_kw` représente maintenant le jalon 2027 ; un appel externe qui ne fournit que cette clé garde un CAPEX constant pour compatibilité. Sans aucune clé, le scénario neutre est utilisé.

`page_parametres` → `scenarios_energie.prix_hydro_reference` → série `scenario['prix_elec_hydro']` année→€/kWh. La fonction part des colonnes spot de `prix_elec_hydro_proposition.csv`, applique le coefficient de surplus et la décote de filière personnalisables (S3–S5 seulement), et ajoute 0,005 €/kWh à tous les mixes. S3 = moyenne des prix des deux filières, avec un partage énergétique 50/50. Le menu personnalisé contourne ce calcul : la série finale de l'utilisateur est transmise directement au LCC. Les champs CF et part de surplus énergétique restent dans `parametres.facteur_charge_production`, et n'agissent pas sur le tarif. Le générateur utilise la même fonction que l'interface pour écrire les CSV actifs.

`LCC.calculer_flux_etude` → une instance de `CalculateurLCC` par année, avec son prix électrique, son CAPEX annuel et `taux_financement_h2`. Le modèle utilise r pour annualiser les deux équipements industriels, puis `abattage.actualiser_flux` actualise les flux annuels du navire à i. Les lignes `flux` contiennent le CAPEX de l'année et le taux de financement ; le CAPEX initial embarqué ne contient aucune usine H₂. Les deux taux ne doivent jamais être liés automatiquement.

`analyse_sensibilite/recalcul_sensibilite.py` lit les consommations et coûts historiques V16, reconstruit les anciens prix (série V17 + 15 €/MWh ; ancien taux de financement égal à i), puis applique la différence de prix H₂ multipliée par la consommation annuelle et actualisée à i. Cette opération est exacte conditionnellement à ces bilans, puisque seul le coût d'approvisionnement H₂ change. Le script utilise le module LCC pour les prix nouveaux et anciens, vérifie les prix historiques aux bornes, conserve les résultats ACV et les autres coûts, puis produit tableaux et figures dans `resultats_V18/`. Les fichiers de départ ne sont jamais modifiés. Voir §10 du mode d'emploi pour les conventions de cette analyse.

## 8. Tests de fonctionnement

Depuis la racine `Interface` :

`python test_v18.py` teste les trajectoires CAPEX, prix et décotes, les facteurs de charge, les deux taux indépendants, les coûts du quai et la dernière année fractionnaire, sans Streamlit ni MATLAB.

```bash
python test_dimensionnement.py
python test_acv_v9.py
python test_etude.py
python test_v11.py
python test_alertes_propulsives.py
```

| Test | Périmètre |
|---|---|
| `test_dimensionnement.py` | Profils de référence, grandeurs techniques et cohérence des entrées |
| `test_acv_v9.py` | Unités des coefficients carburant, sélection des 10 combinaisons ACV, maintenance, doublons |
| `test_etude.py` | Huit études complètes, bilan batterie, LCC, volumes, fichiers de rapport, invariance des entrées |
| `test_v11.py` | 15 variantes mix/prix, CF, sensibilité CAPEX/durée/maintenance, prix personnalisés et après 2050 |
| `test_alertes_propulsives.py` | Totaux de masse/volume, seuils inclusifs et indépendants, cas sans alerte, cohérence du tableau des volumes |

Le test `test_etude.py` utilise le mix S2 et les blocs gros bateau sur les huit profils pour les contrôles de non-régression. Pour une modification UI, tester également le lancement Streamlit, navigation, changement de scénario, réinitialisation, import de CSV, validation et rendu des graphes.

## 9. Simulation dynamique PAC – batterie

Cette section décrit le moteur dynamique MATLAB employé par les pages 2 et 4. Le mode historique utilise le prédimensionnement Python.

### Fichiers et responsabilités

| Fichier | Responsabilité |
|---|---|
| `page_dynamique.py` | Page 4 : widgets des paramètres électriques/mécaniques, validation des données, liste des τ, mode, choix/import du profil, sauvegarde de la configuration maritime et affichage des résultats multi-τ. |
| `dynamique_pac/parametres.py` | Dictionnaires `commande`, `pac`, `batterie`, `moteur`, `parametres` et limites d'origine. Ne pas confondre avec `code python/parametres.py` qui gère les données maritimes. |
| `dynamique_pac/main.py` | `lancer_etude(t,P,p,tau_values,mode,...)` appelle une simulation par τ et calcule les parts énergétiques. `tableaux(etude)` reprend la liste `indicateurs` du script original. `cli()` conserve le profil de test, tracés Matplotlib et export historiques. L'import ne lance plus de simulation. |
| `dynamique_pac/simulation.py` | Interface MATLAB : démarrage paresseux, validation, calcul des consignes, envoi des paramètres, `untitled2.m`, sélection `PAC_DC_boost` ou `PAC_DC_reduit`, récupération des signaux, bilans et contrôles. Les équations et paramètres des modèles Simulink n'ont pas été modifiés. |
| `dynamique_pac/stan.py` | `calculer` garde l'API historique `[SoC_final %, part PAC %, part batterie %]`; `details=True` retourne aussi le dictionnaire complet de la même simulation, sans second appel. |
| `dynamique_pac/raccord.py` | Validation des configurations et profils, conversion W/kW, agrégation de chaînes identiques, intégration de H₂, conversion en capacités installées, calcul de recharge à quai et contrat du bilan pour la boucle de masse. |
| `dynamique_pac/validation.py` | Comparaison précise/réduite et convergence avec les paramètres d'origine ; script CLI, pas d'exécution à l'import. |
| `dynamique_pac/modeles_matlab/` | Dossier des deux modèles Simulink et des scripts MATLAB fournis : `untitled2.m`, `dynamique_reduite.m`. Le chemin peut être remplacé depuis les pages 2 et 4. |
| `test_dynamique.py` | Tests du raccord avec doubles de test de `simulation.simuler` : jamais de simulation factice dans l'application. |

### Graphe d'appel — Page 4 autonome

```text
app.py
└── page_dynamique.afficher_dynamique()
    ├── dynamique_pac.parametres (défauts + édition des widgets)
    ├── dynamique_pac.raccord (validation + lecture du CSV)
    ├── option profil du navire : chaine_puissance.puissance_moteur_diesel_tab()
    ├── dynamique_pac.main.lancer_etude(t, P, p, tau_values, mode, ...)
    │   └── pour chaque tau : dynamique_pac.simulation.simuler(...)
    │       ├── MATLAB Engine, paramètres physiques dans workspace
    │       ├── untitled2.m → paramètres dérivés de commande
    │       ├── profil Omega_ref et Couple_ff
    │       ├── PAC_DC_boost.slx OU PAC_DC_reduit.slx
    │       └── out → dictionnaire signaux + indicateurs (W, J, s, fraction SoC)
    ├── dynamique_pac.main.tableaux(etude) → DataFrames + CSV
    └── graphes Streamlit/Plotly (sous-échantillonnage affichage uniquement)
```

### Graphe d'appel — Calcul maritime (pages 2 et 3)

```text
page_parametres.afficher() → navire, scenario
    scenario['methode_hybride'] = 'MATLAB' ou 'Historique (sans MATLAB)'
    scenario['configuration_matlab'] = paramètres modifiables page 2 (référence maritime ou base page 4)
    │
    └── liens.dimensionner_etude(navire, scenario)
        └── sorties.main(..., dynamique=configuration_matlab ou None)
            ├── fioul : puissance mécanique puis énergie chimique (inchangé)
            └── faisabilite_convergence.puissance_bateau_hydrogene_convergence()
                └── à chaque itération : dimensionner_hydrogene()
                    ├── Historique : lissage + capacité E_u + ratio_pile_batterie
                    └── MATLAB : dynamique_pac.raccord.bilan_navire(t, P_B, cfg)
                        ├── P_B/N (W mécaniques par chaîne)
                        ├── dynamique_pac.stan.calculer(..., details=True)
                        │   └── dynamique_pac.simulation.simuler(...) → MATLAB
                        ├── agrégation des énergies et pics × N
                        ├── consommation.hydrogene(t_P_pac, P_pac, P_nom) × N
                        ├── capacité nominale batterie, puissance nominale PAC/moteur
                        └── énergie recharge quai depuis SoC
                    └── masse_composants_hydrogene → nouvelle_geometrie → réitération
            └── navir_H2 (source_bilan, bilan_pile_batterie, dimensionnement, ...)
                └── liens.calculer_etude(...)
                    ├── coef → interface.ACV (H2 en kg, fioul en MJ)
                    ├── LCC.calculer_flux_etude (capacités installées, recharge, H2)
                    │   └── abattage.calcul_hydrogene / calcul_diesel
                    └── coût d'abattement → page_resultats.afficher_resultats()
```

### Contrat de configuration et conventions

La page 2 construit `scenario['configuration_matlab']` dans l'axe énergie à partir de `configuration_reference(P_n)` ou de la configuration enregistrée page 4. Les champs sont indépendants par navire et base ; toute modification invalide le calcul. Le dictionnaire contient `parametres`, `nombre_chaines`, `puissance_nominale_pac_W`, `tolerance_energie_propulsive`, `mode`, `dossier_matlab`, `pas_profil`, `pas_max_reduit`, `rendement_recharge_quai`. La page 4 peut charger la configuration validée de la page 2, ou sauvegarder sa propre configuration comme base facultative. Les résultats multi-τ restent indépendants et ne remplacent pas la simulation sur le profil du navire.

`simulation.py` ne démarre plus MATLAB à l'import ; le moteur dédié est démarré à la demande et réutilisé, avec verrou pour sérialiser les simulations qui partagent le workspace. Le répertoire est défini explicitement, les modèles précédemment chargés sont fermés si le chemin change, les variables du workspace sont nettoyées avant envoi ; fermeture à la sortie du processus. Le chemin d'origine `untitled2.m` et les noms de signaux sont conservés. Les deux SLX, `dynamique_reduite.m` et le script original `untitled2.m` sont fournis. Le script est exécuté après le transfert des paramètres et avant la construction des consignes. `scipy.integrate.trapezoid` remplace `np.trapezoid` pour compatibilité NumPy ; la grille courte conserve les horodatages du profil d'entrée. Des contrôles empêchent les profils/pas démesurés ou une simulation incomplète. Le script `validation.py` permet de réaliser une comparaison et une étude de convergence avec les modèles originaux.

`stan.calculer(details=True)` renvoie `(resume, resultats_simulation)` ; `resume` contient les pourcentages, tandis que `resultats_simulation` contient des J, W, A, V, s et des fractions SoC. Dans `raccord.bilan_navire`, les énergies deviennent des kWh par division par 3,6e6 et multiplication par N ; les parts sont remises en fractions par division par 100. `bilan_pile_batterie['source']` identifie MATLAB ; `part_batterie_nette` est signée. `energie_bus_kwh` désigne l'énergie électrique nette des sources selon le modèle, non une nouvelle intégration des puissances historiques. `energie_quai_trajet_kwh` est calculée séparément depuis l'intégrale `N*Q_Ah*(kappa_1*(s0-sf)+kappa_2*(s0²-sf²)/2)/1000`, bornée à zéro ; un surplus de SoC final n'est pas crédité. Le déficit stocké est divisé par `rendement_recharge_quai` (1 par défaut) ; Le périmètre ACV exclut la recharge à quai. Ne pas appliquer l'ancienne identité pile + quai = demande électrique à cette branche.

Dans `dimensionner_hydrogene`, `p_pile` représente les points de la puissance PAC simulée (pas la puissance nominale). `puissance_pile_nom_W` est la puissance installée totale utilisée par la boucle de masse et `sorties.main`. `batterie_wh` représente la capacité nominale installée `N*Q_Ah*(kappa_1+kappa_2/2)` ; pas de majoration historique de la capacité utile. `puissance_moteur_nom_W` vaut `N*C_n*Omega_n`. `Pmoy_mecanique_H` utilise l'énergie propulsive réelle intégrée, tandis que `Pmoy_H` reste une puissance chimique issue de la masse H₂. La chaîne DC historique et son facteur 1,1 ne sont pas réutilisés pour la consigne MATLAB ; le modèle dynamique calcule déjà ses propres pertes. `LCC.py` reçoit les capacités nominales agrégées et multiplie le coût fixe du moteur par `nombre_moteurs_H`. La puissance maximale réelle de la PAC est distincte de la capacité installée. Les coefficients d'impact restent calculés selon leurs conventions précédentes.

### Paramètres maritimes et raccord du coût à quai

- `dynamique_pac/parametres_maritimes.py` : dictionnaire `PARAMETRES_MARITIMES` et fabrique `configuration_reference(P_n)`. Similitude ×1000 en puissance et ×20 en tension, capacité et limites batterie de référence ; voir mode d'emploi.
- `page_parametres.py` : construit la configuration MATLAB dans le bloc énergie ; `page_dynamique.py` : peut charger la configuration validée, tester plusieurs τ et enregistrer une base personnalisée.
- `raccord.bilan_navire` : P demandée moteur, puissance PAC brute, pas de rendement externe. Les pertes internes du modèle réduit restent calculées. La conversion de P_pac en consommation H₂ utilise la loi de rendement pile + compresseur du projet.
- `energie_batterie_a_restituer_kwh` = déficit d'énergie stockée au retour (intégrale U_oc ds). `energie_quai_trajet_kwh` = déficit / rendement_recharge_quai. Le surplus final n'est pas crédité. LCC : `energie_quai_annuelle = energie_quai_trajet_kwh * t_util / duree_trajet_h`, puis `opex_electricite_quai = energie_quai_annuelle * fraction * prix_annuel(prix_elec_quai, annee)`. Le prix d'électricité H₂ n'intervient pas dans ce poste. `flux` fournit `energie_quai_kwh`, le prix portuaire et l'OPEX pour chaque année. Le périmètre ACV exclut la recharge à quai.
- Fichiers fournis : `PAC_DC_boost.slx`, `PAC_DC_reduit.slx`, `dynamique_reduite.m`, `untitled2.m`. La fonction dans le modèle réduit est identique au .m fourni. Ne pas modifier le .m seul en espérant actualiser le bloc. `untitled2.m` est fourni sans modification (gains de commande et paramètres dérivés).
- `test_dynamique.py` contrôle les valeurs de référence, un déficit SoC non nul, la charge achetée, la multiplication par le tarif portuaire et l'indépendance du coût H₂ face à un changement de ce tarif. Les simulations factices sont réservées aux tests Python.

### Script de réglage `untitled2.m` — rôle et interfaces

Le script `untitled2.m` calcule les gains et paramètres dérivés attendus par `simulation.py`. Il ne prend pas d’arguments formels : il lit les paramètres du workspace MATLAB et y écrit les variables dérivées. Il est lancé à chaque simulation, donc à chaque changement de τ et de configuration physique.

| Ensemble | Entrées principales | Variables produites et rôle |
|---|---|---|
| Commande | `Omega_n`, `epsilon`, `T_s` | `Omega_sat = Omega_n*epsilon`, `T_r = 1.5*T_s` : écart de vitesse avant saturation, retard de commande |
| PI DC | `L`, `R_d`, `w_c`, `tau_filtre` | `T_i = L/R_d`, `K_p = L*w_c*sqrt(1+(tau_filtre*w_c)^2)` |
| Charge mécanique | `C_n`, `Omega_n`, `C_max` | `k_Q = C_n/Omega_n^2`, `C_dispo = C_max-C_n` |
| PI courant moteur | `L_m`, `R_m`, `w_cc`, `tau_filtre` | `T_ic = L_m/R_m`, `K_pc = L_m*w_cc*sqrt(1+(tau_filtre*w_cc)^2)` |
| PI vitesse | `J`, `f`, `w_cc`, `wc_Om2`, `C_dispo`, `Omega_sat`, `tau_filtre` | `Ti_Om = J/f`, `wc_Om1 = w_cc/10`, `wc_max = min(wc_Om1,wc_Om2)`, `wc_Om3 = C_dispo/(J*Omega_sat)`, `wc_Om = min(wc_max,wc_Om3)`, `Kp_Om = J*wc_Om*sqrt((1+(wc_Om/w_cc)^2)*(1+(wc_Om*tau_filtre)^2))` |

Ordre d’exécution : `simuler` valide le profil et les fichiers → initialise/nettoie le workspace → transmet les paramètres → exécute `untitled2.m` → applique l’éventuel `k_Q_charge` explicite → construit `Omega_ref` et `Couple_ff` → charge/configure le SLX correspondant → simule → récupère les signaux et compteurs. Le calcul du PI vitesse dépend de la réserve de couple : choisir `C_max > C_n` et des paramètres strictement positifs. Les gains suivent les conventions de Stan.

Le script ne nécessite pas d’appel explicite à un autre fichier .m. Les modèles SLX nécessitent une installation MATLAB/Simulink et les dépendances décrites dans le mode d'emploi.
