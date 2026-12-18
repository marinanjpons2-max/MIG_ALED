# MIG ALEF — Mode d’emploi

**Version 18.2 · Décembre 2026 · Mines Paris – PSL**

Comparaison d'une propulsion fioul et d'une propulsion électrique hybride pile à combustible PEMFC / batterie, avec stockage d'hydrogène liquide. Ce guide présente les étapes d’installation, de paramétrage et d’interprétation des résultats. Le document [ARCHITECTURE_CODE.md](ARCHITECTURE_CODE.md) est destiné aux personnes qui maintiennent le code.

## 1. Installation et démarrage

1. Décompresser l'archive dans un dossier neuf et ouvrir le dossier `Interface` dans VS Code.
2. Installer Python (3.10 ou plus récent ; une version compatible avec MATLAB Engine pour le mode MATLAB). Dans le terminal, depuis `Interface`, exécuter :

   ```bash
   python -m pip install -r requirements.txt
   python -m streamlit run "code python/app.py"
   ```

   Sur macOS ou Linux, utiliser `python3` si `python` n'est pas reconnu. Ouvrir l'adresse locale affichée dans le terminal si le navigateur ne s'ouvre pas automatiquement. Arrêter le serveur avec Ctrl+C.
3. Ne pas déplacer séparément les scripts ou les répertoires de données. Le code résout leurs chemins par rapport au dossier du projet.

## 2. Déroulement d'une étude

| Page | Action |
|---|---|
| 1. Présentation | Lire l'objectif et télécharger le présent guide. |
| 4. Simulation PAC-batterie | Configurer la chaîne et effectuer des essais autonomes ; importer ou exporter la configuration de la page 2 (voir §9). |
| 2. Paramétrage | Choisir le navire, le profil, les composants, le mix ACV, les prix et les paramètres économiques. Valider les paramètres. |
| 2. Validation et calculs | Tester le dimensionnement seul, ou lancer l'étude complète (ACV et économie). Accepter explicitement l'interpolation si le profil présente des interruptions. |
| 3. Résultats | Consulter les résultats techniques, environnementaux et économiques ; télécharger le rapport HTML ACV. |

La page 2 est structurée en quatre blocs, suivis des commandes de validation et de calcul :

| Bloc | Contenu |
|---|---|
| 1. Paramètres du bateau | Navire, géométrie, profil de vitesse, marges et coût de construction de la coque. |
| 2. Évolution technologique | Choix du niveau pour chaque batterie, pile et réservoir H₂, puis ouverture des caractéristiques spécifiques ; moteurs et réservoir fioul dans le même bloc. |
| 3. Scénario ACV | Taille de navire et mix de production H₂. |
| 4. Scénario énergie | Actualisation, année de mise en service, paramètres électriques et mécaniques MATLAB, électrolyseur, facteurs de charge, prix H₂, quai et MGO. |

Les sous-sections sont repliables. Les valeurs sont préremplies depuis les CSV, mais les modifications restent dans la session Streamlit et n'écrasent pas les données sources. Une modification des paramètres invalide les résultats précédents : valider et recalculer. « Réinitialiser toute l'étude » restaure les références. Conserver les paramètres, les tableaux et les rapports pour archiver une étude.

## 3. Paramétrer le navire et le trajet

### Géométrie

Les valeurs de référence sont dans `data/donnees_reference.csv` (une colonne par navire). Ne pas confondre tirant d'eau avant `T_F` et durée de vie `T_vie`.

| Champ | Définition et unité |
|---|---|
| L, B | Longueur et largeur à la flottaison (m) |
| T_A, T_F | Tirants d'eau arrière et avant (m) |
| volume | Volume immergé de carène (m³) |
| lcb | Position longitudinale du centre de carène (% de L, positif vers l'avant) |
| h_tot | Hauteur totale de coque (m) |
| m_vol | Masse volumique apparente de coque (kg/m³), pas la densité de l'acier |
| T_vie, t_util | Durée de vie (ans), utilisation annuelle (h/an) |
| C_M, C_WP | Coefficients de maître-couple et de flottaison, sans dimension |
| A_BT, h_B, A_T | Aire du bulbe (m²), hauteur de son centre (m), aire du tableau arrière (m²) |
| C_stern, C_BTO | Paramètres de forme arrière / propulseur |
| d_thruster, k_S | Diamètre du propulseur transversal (m), rugosité (m) |
| S, i_E | Surface mouillée (m²), demi-angle d'entrée (°) |
| P_n | Puissance nominale de référence (W), issue du CSV, non modifiable dans la page |

Le volume total est recalculé : `v_tot = volume + L*B*(h_tot - (T_A+T_F)/2)`. C'est une approximation géométrique et non la mesure d'un volume habitable. Les valeurs par défaut de `d_thruster`, `C_BTO` et `k_S` sont respectivement 0, 0,003 et 150 µm en l’absence de valeur de référence. La géométrie hydrodynamique est calculée pour un moteur et une hélice. Le mode MATLAB permet de simuler N chaînes électriques identiques partageant uniformément cette demande mécanique (voir §9).

### Profil de vitesse

Choisir un profil de référence, importer un CSV personnalisé ou utiliser explicitement le profil aléatoire de démonstration. Formats acceptés : `t,v`, `temps_s,SOG_m_s`, `temps_ecoule_s,SOG_m_s` (secondes, mètres/seconde, CSV UTF-8 séparé par virgules).

```csv
t,v
0,0
60,2.5
120,3.8
180,3.8
240,0
```

Les instants doivent être ordonnés et les vitesses non négatives ; au moins deux instants distincts et une vitesse non nulle sont nécessaires. Les doublons d'horodatage sont automatiquement fusionnés par moyenne arithmétique, avec une alerte ; les fichiers originaux ne sont pas modifiés. Les interruptions de plus de dix fois le pas médian sont signalées. L'intégration trapézoïdale suppose une évolution linéaire de la puissance entre deux mesures. Pour un trajet représentatif, privilégier un profil continu. La vitesse AIS sur le fond (SOG) est assimilée à la vitesse dans l'eau. L'affichage peut être allégé à environ 10 000 points ; le calcul garde tous les points.

Huit profils de référence sont fournis, nommés selon les identifiants du CSV. Pour le mégayacht, utiliser un profil personnalisé. Le profil aléatoire permet de tester l’interface ; il ne représente pas un trajet réel.

### Dimensionnement — réglage de la fenêtre de lissage

Dans le mode historique (sans MATLAB), la marge de stockage est de 25 % par défaut et la marge de batterie de 10 %. La marge de 10 % sur la puissance du bus DC est un paramètre distinct de ces deux marges.

Dans « Paramètres du bateau » → « Profil de vitesse et marges », régler la **fenêtre de lissage de la pile (en secondes)**. Le lissage s'applique à la puissance demandée au bus DC, calculée à partir de la vitesse, et non directement à la vitesse. La consigne de la pile est la moyenne arithmétique causale des points de puissance compris entre l'instant courant et cet instant moins la fenêtre. La batterie fournit (ou absorbe) la différence entre la puissance demandée et celle de la pile.

Le choix de la fenêtre est indispensable au bon dimensionnement :

- **Fenêtre trop courte :** elle ne contient parfois qu'une seule mesure ; la pile suit presque instantanément la demande, la puissance résiduelle et la capacité calculée de la batterie peuvent devenir nulles ou irréalistes. Le code retient au minimum le pas médian du profil, mais cela ne garantit pas un lissage suffisant si les mesures sont irrégulières.
- **Fenêtre trop longue :** elle atténue les pics et ralentit la réponse de la pile. La batterie doit alors compenser les variations pendant des durées plus longues ; sa capacité, sa puissance, sa masse et le tirant d'eau recalculé peuvent devenir trop importants, ou le dimensionnement ne pas converger.

**Procédure de réglage :** repérer le pas médian du profil et les durées caractéristiques d'accélération, de manœuvre et de croisière. Partir de la valeur par défaut de 60 s si elle est adaptée au profil, puis tester plusieurs fenêtres couvrant plusieurs points de mesure. Par exemple, pour des observations espacées de 60 s, comparer des fenêtres de 300, 600 et 1 800 s si elles sont pertinentes au regard des manœuvres du navire. Relancer le dimensionnement après chaque modification et comparer la puissance nominale de la pile, la capacité et la puissance de la batterie, le bilan énergétique et les rapports de masse et de volume. Retenir une fenêtre cohérente avec la dynamique attendue de la pile et les besoins de propulsion ; ne pas retenir une valeur uniquement parce qu'elle permet au calcul de converger. En cas d'interruption importante du profil, utiliser un relevé continu plutôt que d'augmenter artificiellement la fenêtre.

Le mode historique dimensionne la capacité utile E_u majorée et utilise un bilan de batterie idéal. La fenêtre de lissage n'est pas utilisée en mode MATLAB : la constante de temps de la pile, la capacité et les limites électriques sont alors renseignées dans la configuration de la simulation (voir §9).

## 4. Choisir les composants et les hypothèses économiques

Les scénarios de batterie et de pile, moteurs et réservoirs sont préremplis depuis `data/donnees_scenarios.csv`. Choisir indépendamment le niveau d’évolution de la batterie, de la pile et du réservoir H₂, puis ouvrir « caractéristiques spécifiques » sous le composant pour modifier les valeurs. Les trois niveaux signifient :

- **− : technologie actuelle**, sans évolution par rapport à aujourd’hui.
- **Sans signe : évolution probable**, dans la continuité des projets en cours, sans rupture technologique.
- **+ : évolution ambitieuse**, avec progrès plus importants (efficacité, densité, durée de vie, coûts, selon les paramètres disponibles).

Les niveaux de batterie et de pile correspondent aux trois jeux de données du CSV. Les trois niveaux du réservoir H₂ partagent une référence initiale commune ; leurs réglages personnalisés sont mémorisés séparément dans la session. Pour les moteurs, le type rapide/semi-lent/lent est un choix technique. Les prix de référence sont modifiables dans les sections de chaque composant.

| Grandeur | Unité / convention |
|---|---|
| Batterie | kg/kWh, m³/kWh, €/kWh de capacité |
| Pile et moteurs | kg/kW, m³/kW ; €/kW de puissance |
| Réservoir | kg de réservoir/kg de carburant, €/m³ de liquide stockable |
| Coque | €/m³ de volume total de coque |
| Durée de vie embarquée | Heures de fonctionnement |
| Maintenance moteur | €/kW par intervention ; intervalle calendaire en années |
| Maintenance autres composants | €/intervention ; intervalle calendaire en années |

Les coûts des moteurs sont la somme d'un montant fixe et d'un coût proportionnel à la puissance, appliquée à chaque achat/remplacement. Les coûts des réservoirs sont convertis en interne par `prix_m3/(rho*PCI)` ; densités 70,8 et 900 kg/m³, PCI 33,3 et 12 kWh/kg (H₂ et fioul). Avec 3 562 et 900 €/m³, on obtient 1,5108 et 0,0833 €/kWh PCI de capacité. Les masses stockables incluent déjà la marge. Aucun facteur de volume extérieur ou taux de remplissage additionnel n'est appliqué. La maintenance de coque est exclue des deux alternatives, mais son coût de construction initial est conservé. La coque économique est commune aux deux alternatives.

Les régressions de maintenance moteur donnent 0,837104 €/kW électrique et 79,425335 €/kW thermique par intervention. Les points figurent dans `data/maintenance_points.csv` ; conversion à 17 000 IDR/EUR, non indexée. Les intervalles de maintenance sont fixés par défaut à 5 ans pour le moteur électrique et 1 an pour le moteur thermique. Le LCC comptabilise les postes de maintenance renseignés. Le recyclage économique est exclu. Ne pas confondre maintenance et remplacement à fin de vie.

Le rendement thermique et la loi de rendement de la pile sont appliqués au bilan physique. La loi de rendement de la pile dépend de la puissance. Aucun carburant pilote n'est consommé. Le guide d’architecture précise les paramètres utilisés dans chaque module.

## 5. ACV et production d'hydrogène

Choisir petit ou gros navire selon le seuil indicatif de 5 000 GT (jauge, pas tonnes). Ce choix sélectionne les blocs batterie/fioul et les séries de prix MGO associées. Les cinq mixes sont ceux de l'export OpenLCA `data/resultats_acv.json` :

| Scénario | Mix | Climat (kg CO₂eq/kg H₂) | Prix par défaut |
|---|---|---:|---|
| 1 | Décarbonation pessimiste | 6,920 | Haut |
| 2 | Décarbonation optimiste (inspiré de N1) | 3,113 | Central |
| 3 | 50 % PV / 50 % éolien | 3,227 | Central |
| 4 | 100 % PV | 3,825 | Central |
| 5 | 100 % éolien | 2,630 | Central |

Les quantités de mix ne sont pas renormalisées. Les impacts sont constants durant la vie du navire et ne sont pas recalculés lorsque les paramètres économiques changent. Les coefficients carburant sont en kg H₂ et MJ PCI fioul. La combustion du fioul est déjà incluse ; ne pas la rajouter. L’ACV porte sur le périmètre de l'inventaire OpenLCA ; la recharge à quai est comptabilisée dans le LCC uniquement.

### Paramètres de production

Dans le bloc 4, ouvrir **Production d’hydrogène : électrolyseur et facteurs de charge**. Choisir la trajectoire technologique du rapport, puis modifier si nécessaire ses deux jalons en €/kW électrique installé :

| Trajectoire | 2027 | 2050 | Variation totale |
|---|---:|---:|---:|
| Pessimiste | 450 | 360 | −20 % |
| Neutre (référence) | 450 | 270 | −40 % |
| Optimiste | 450 | 180 | −60 % |

Les valeurs intermédiaires suivent un taux composé constant : `CAPEX(a) = CAPEX2027 × (CAPEX2050/CAPEX2027)^((a−2027)/23)`. Après 2050, le dernier CAPEX est conservé ; si un jalon personnalisé est nul, interpolation linéaire. Il s’agit du coût de production d’un équipement représentatif neuf à chaque année, pas du suivi d’une usine achetée en 2027. Source des jalons : tableau « Trajectoire CAPEX électrolyseur » du rapport du projet (références IEA/IRENA du rapport).

Durée de vie : 20 ans ; maintenance : 5 % du CAPEX/an ; coût réel du capital de production H₂ : 5 %/an. Ces trois paramètres sont modifiables indépendamment. Consommations fixes pour cette version : 56 kWh/kg H₂ gazeux et 10 kWh/kg H₂ liquide. Liquéfacteur : 2 100 €/(kg/jour) de capacité, 4 %/an, 20 ans. Il utilise le même prix et facteur de charge que l'électrolyseur. Pas de pertes massiques de liquéfaction, de stockage tampon industriel, de transport ni de remplacement distinct des stacks dans le prix du H₂.

S1/S2 : facteur effectif 7 500/8 760. Pour S3 à S5, saisir les facteurs de charge photovoltaïque et/ou éolien et la fraction de leur énergie accessible en surplus. Valeurs initiales : 15 % PV, 25 % vent ; fractions accessibles 76,10 % et 68,49 % (valeurs du scénario de référence). Le facteur effectif d'une filière est leur produit ; pour S3, moyenne harmonique des deux facteurs effectifs (50/50 en énergie et puissance électrolyseur égale à la somme des puissances EnR de référence). Cela donne 1 200, 1 000, 1 500 heures équivalentes/an pour S3, S4, S5. Les heures sont calculées, non saisies.

Le coût fixe d'électrolyse par kg est `56 * CAPEX * (CRF + maintenance_fraction) / (8760 * CF)`, où CRF annualise le capital ; `8760*CF` représente les heures équivalentes pleine puissance. La consommation spécifique multipliée par le prix électrique donne le coût variable. Les coûts industriels sont inclus dans le prix du carburant, jamais ajoutés au CAPEX embarqué.

## 6. Prix de l'énergie et personnalisation

Prix électriques en euros constants 2024, hors TVA. Taux d'actualisation réel du LCC du navire par défaut : 3,2 %. Ce taux est distinct du coût réel du capital de production H₂ (5 %). Le CRF de l'électrolyseur et du liquéfacteur vaut `r/(1−(1+r)^(-n))`, avec r le coût réel du capital de production (WACC ou taux équivalent) et n la durée de vie. Si r=0, CRF=1/n. À 5 % et 20 ans, CRF≈8,02 %/an. L'électrolyseur n'est pas acheté par le navire : sa charge financière est incluse dans le prix du H₂. Le LCC ramène ensuite les coûts futurs à t=0 avec `1/(1+i)^t`, où i est le taux réel d'actualisation du navire. Aucune inflation n'est ajoutée. Les émissions cumulées ne sont pas actualisées. Année de mise en service : 2027 ou après. La série MGO est utilisée dans sa base monétaire d’origine.

| Tarif | Bas | Central | Haut |
|---|---:|---:|---:|
| Mix français, dès 2030 (€/MWh) | 55 | 75 | 100 |
| Surplus 50/50, 2050 (€/MWh) | 25,63 | 33,88 | 44,19 |
| Surplus PV, 2050 (€/MWh) | 21,50 | 28,10 | 36,35 |
| Surplus éolien, 2050 (€/MWh) | 29,75 | 39,65 | 52,03 |
| Contrat à quai (€/MWh) | 120 | 155 | 200 |

Chaque mix peut choisir indépendamment une des trois variantes de marché CRE (Bas, Central, Haut). S1 et S2 utilisent le spot + 5 €/MWh ; ils diffèrent en ACV et par leur choix de marché par défaut, pas par les trois séries de prix possibles.

Pour S3–S5, le modèle utilise `p = k_surplus × (1−d) × spot + 5` en €/MWh. Le coefficient de prix k_surplus, modifiable entre 0 et 1, vaut 0,55 en référence (hypothèse du projet à partir de l'étude CRE du surplus photovoltaïque résidentiel, appliquée aux deux filières). La décote d est une réduction de la valeur de marché de la filière, **ni un taux d'inflation ni le taux d'actualisation**. Les deux sont indépendants des facteurs de charge et des fractions de production accessibles en surplus.

| Décote | PV 2025 → 2050 | Éolien 2025 → 2050 |
|---|---:|---:|
| Référence CRE (hypothèse du projet) | 20 % → 40 % | 5 % → 10 % |
| Faible (×0,5) | 10 % → 20 % | 2,5 % → 5 % |
| Forte (×1,5) | 30 % → 60 % | 7,5 % → 15 % |
| Sans décote | 0 % → 0 % | 0 % → 0 % |
| Personnalisée | Saisie des jalons | Saisie des jalons |

Les options faible et forte sont les variantes de sensibilité définies par le projet. Interpolation linéaire entre 2025 et 2050, gel après 2050. En S3 le prix est la moyenne 50/50 des deux filières (en énergie). Les champs sont accessibles sous « Électricité pour H₂ » uniquement pour S3–S5 et un tarif non personnalisé. Le prix indicatif s'actualise automatiquement lorsqu'un champ change. Le 5 €/MWh correspond à l'hypothèse réseau HTB2 sans abattement du volet hydrogène RTE 2024 p. 73 ; pas d'autre frais chiffré. 

Pour H₂ et quai, sélectionner « Personnalisé », coller les valeurs dans le champ ou importer un CSV UTF-8. Les prix sont en €/kWh, avec point décimal ; le premier point doit être au plus tard l'année de mise en service. Les prix doivent être non négatifs et les années uniques.

```csv
annee,prix
2027,0.08
2035,0.06
2050,0.04
2060,0.035
```

Interpolation linéaire entre années, dernier prix constant ensuite. Les séries personnalisées électriques peuvent dépasser 2050. Le fioul (€/MWh) nécessite toutes les années entre ses points, et est gelé à 2050. Les contrats à quai prédéfinis sont constants et ne comportent pas d'aléa horaire. Les saisies personnalisées ne modifient pas les CSV sources. Pour H₂, elles représentent le prix final payé, frais réseau inclus : aucune décote ni coefficient de surplus de prix ne sont appliqués une seconde fois. Les facteurs de charge restent applicables même avec un prix personnalisé.

## 7. Lire et contrôler les résultats

- **Dimensionnement :** puissance pile et moteur (kW), capacité batterie (kWh), masses de carburant stockables (kg), puissances chimiques moyennes (kW). Les masses consommées sont distinctes des masses stockables avec marge.
- **Bilan pile-batterie :** en mode historique, batterie pleine au départ et somme des parts nettes pile et quai égale à 100 % de l’énergie du bus idéal. En mode MATLAB, le SoC initial est modifiable et la recharge à quai est déterminée par le déficit d’énergie stockée, corrigé du rendement de recharge (voir §9). Les parts nettes PAC et batterie totalisent 100 % de l’énergie électrique nette si celle-ci est positive ; la part quai est distincte. La décharge brute ne représente pas l’électricité achetée à quai.
- **Tirant, masse et volumes :** comparaison des deux géométries, des masses embarquées et des volumes minimaux des appareils propulsifs. Les rapports hydrogène/fioul sont visibles sur la page 3. Ce n'est pas une validation d'implantation, de stabilité ou de conformité réglementaire. L'enveloppe extérieure des réservoirs et les auxiliaires ne sont pas comptés dans les volumes.
- **ACV :** résultats absolus dans les unités OpenLCA et relatifs à la référence fioul. Le rapport HTML est enregistré dans `Results/` avec un nom unique ; on peut le télécharger depuis la page. Pour un impact de référence nul ou négatif, interpréter les ratios avec prudence.
- **LCC :** investissement initial, remplacements aux dates d'usure, OPEX par année, coût actualisé. Le CAPEX annuel équivalent est un indicateur et n'est pas additionné aux achats réels. L'électricité à quai est payée dans le LCC. La dernière année fractionnaire est proratisée.
- **Abattement :** (coût actualisé H₂ − coût actualisé fioul) / (émissions fioul − émissions H₂) en €/tCO₂eq. Les impacts sont cumulés, non actualisés. Si les émissions évitées sont nulles ou négatives, le coût d'abattement est non défini. Un coût négatif avec émissions évitées positives indique une économie nette.

### Alertes de l'interface

| Alerte | Action |
|---|---|
| Données manquantes / invalides | Compléter ou corriger les champs avant validation. |
| Doublons | Fusion automatique ; vérifier les valeurs divergentes. |
| Interruptions | Accepter explicitement l'approximation ou importer un profil plus complet. |
| Masse appareil propulsif hydrogène ≥ 2 × celle du fioul | Vérifier le déplacement, la charge utile et le dimensionnement. |
| Volume minimal appareil propulsif hydrogène ≥ 3 × celui du fioul | Vérifier l’implantation, la place disponible et les conséquences sur le volume utile. |
| Boucle de masse non convergée / tirant impossible | Ne pas exploiter les résultats ; l'étude complète est bloquée en l'absence de convergence. |
| Maintenance non chiffrée | Le poste concerné est exclu du calcul. |
| Batterie nulle / variation de tirant importante | Contrôler le profil, la fenêtre et la géométrie. |

### Calcul des rapports de masse et de volume

Les deux variantes sont comparées pour le même trajet, au départ, avec la marge de stockage déjà appliquée. La masse fioul est la somme moteur thermique + fioul embarqué + réservoir sec. La masse hydrogène est la somme moteur électrique + pile + batterie + hydrogène embarqué + réservoir sec. Les masses de moteurs et de pile sont calculées en kg/kW, celles des batteries en kg/kWh et des réservoirs en kg de réservoir par kg de carburant stockable.

Le volume minimal fioul est la somme du volume du moteur et du liquide stockable (masse fioul / 900 kg/m³). En hydrogène : moteur électrique + pile + batterie + liquide stockable (masse H₂ / 70,8 kg/m³). Les volumes spécifiques des autres équipements sont les valeurs du scénario sélectionné. Le volume minimal exclut les enveloppes des réservoirs, l'isolation, la tuyauterie et les auxiliaires.

Les seuils sont inclusifs (rapport de masse ≥ 2 ou rapport de volume ≥ 3), indépendants et non bloquants. Ils s'appliquent aux modes historique et MATLAB ; ils ne sont pas des limites réglementaires. La masse du moteur est comptée dans le bilan propulsif ; la boucle masse–tirant porte sur le carburant, le stockage, la pile et la batterie. L’interface signale également une variation du tirant supérieure à 30 % et bloque le calcul en cas d’erreur physique.

## 8. Sources

Sources de référence du projet :

- EMSA, *Potential of Hydrogen as Fuel for Shipping* (2023), tableau 17 p. 60, réservoir et alimentation : https://www.emsa.europa.eu/we-do/digitalisation/port-state-control/download/7646/5062/23.html#page=61
- ABS, *Hydrogen as Marine Fuel*, tableau 2 : https://ww2.eagle.org/content/dam/eagle/publications/whitepapers/hydrogen-as-marine-fuel-whitepaper-21111.pdf#page=9
- Koenhardono et Amiadji (2018), tableaux 5 et 6, interventions moteur : https://doi.org/10.1051/matecconf/201817701011
- CRE, rapport 2026-01, p. 38, hypothèses de marché et décotes : https://www.cre.fr/fileadmin/Documents/Rapports_et_etudes/2026/Rapport_Maj_BILAN_AO_2025.pdf#page=38
- CRE, délibération 2026-92 du 29 avril 2026, section 3.2, figure 5 p. 9 et note p. 10, surplus PV : https://www.cre.fr/fileadmin/Documents/Deliberations/2026/290426_2026-92_Avis_S21.pdf#page=9
- RTE, *Bilan prévisionnel 2023-2035*, chapitre 11, Volet hydrogène (septembre 2024), p. 73, coût du réseau HTB2 sans abattement : https://assets.rte-france.com/prod/public/2024-09/BP2023%20-%20Chapitre%2011.%20Volet%20hydrog%C3%A8ne_09.2024.pdf#page=73
- RTE, bilan électrique 2025, prix : https://analysesetdonnees.rte-france.com/bilan-electrique-2025/prix
- Port de Toulon, tarifs 2026 p. 4–5 (référence quai) : https://www.portsradetoulon.com/sites/g/files/mwbcuj2051/files/2025-12/1-TOP%20EMTC%2023A%202026%20%20-%20Escales%20%26%20Trafics.pdf#page=5
- Export ACV fourni par l'équipe `resultats_acv(3).json`, conservé en `data/resultats_acv.json`.

Les conventions de calcul et les unités des données sont détaillées dans le guide d’architecture.

## 9. Simulation dynamique PAC – batterie

### Prérequis MATLAB

Le mode historique fonctionne sans MATLAB. La page 4 et le mode MATLAB de l'étude principale nécessitent une installation locale de MATLAB, Simulink, les éventuelles bibliothèques nécessaires aux modèles et une version de **MATLAB Engine for Python** compatible avec les versions installées de MATLAB et Python. Pour installer le moteur, suivre la documentation MathWorks de la version de MATLAB utilisée ; selon la version, `python -m pip install matlabengine` (version compatible) ou une installation depuis le répertoire `extern/engines/python` de MATLAB est nécessaire. Vérifier depuis le même interpréteur que Streamlit :

```bash
python -c "import matlab.engine; print('MATLAB Engine disponible')"
```

Les cinq scripts Python de Stan sont inclus dans `code python/dynamique_pac/`. Les deux modèles `PAC_DC_boost.slx` et `PAC_DC_reduit.slx`, ainsi que `dynamique_reduite.m`, sont fournis dans `modeles_matlab/`. La fonction réduite embarquée dans le SLX est identique au fichier .m fourni ; modifier le fichier .m seul ne met pas à jour le bloc embarqué. `untitled2.m`, le script original de calcul des gains et paramètres dérivés, se trouve dans le même dossier. Les quatre fichiers sont disponibles dans l’archive. Si un dossier MATLAB externe est renseigné sur la page 2 ou 4, il doit contenir le script et le modèle correspondant au mode sélectionné, ainsi que leurs éventuelles dépendances. Le moteur démarre au premier calcul. MATLAB et Simulink doivent disposer de licences actives et être compatibles avec les modèles fournis.

### Essai autonome (page 4)

1. Ouvrir les sections commande, PAC/boost, batterie, moteur/mécanique, limites constructeur. Les valeurs sont celles de `dynamique_pac/parametres.py`, initialement une chaîne de **880 W** nominaux (`C_n = 8,8 N·m`, `Omega_n = 100 rad/s`). Elles ne sont pas automatiquement adaptées au bateau. `tau_pac` est fixé par la liste de constantes de temps. La capacité `Q_Ah` est celle d'une chaîne ; le SoC est une fraction de 0 à 1. Une limite de courant `inf` signifie qu’aucune borne finie n’est imposée dans le modèle. Le champ facultatif `k_Q_charge` remplace `C_n/Omega_n²` si renseigné.
2. Saisir les constantes de temps en secondes (exemple `1 5 10`, séparateur espace ou point-virgule ; utiliser le point décimal) et sélectionner `transitoire` (PAC_DC_boost, pas fixe très fin, essai court) ou `long_trajet` (PAC_DC_reduit, solveur ode15s à pas variable). Les deux modes utilisent MATLAB. Les pas de profil et du solveur sont réglables dans la section avancée. Les pas ne changent pas la liste des mesures d'entrée ; les points d'entrée sont conservés dans le profil interpolé. Le pas par défaut du profil long trajet est de 1 s (grille historique courte pour ≤ 60 s). Protection mémoire : maximum estimé de 2 millions de points interpolés/pas maximaux sur long trajet, 20 millions de pas fixes transitoires ; si nécessaire utiliser un extrait ou augmenter les pas du modèle réduit avec une étude de convergence. Une augmentation du pas ne garantit pas la précision ni un temps de calcul acceptable.
3. Choisir le profil de puissance propulsive **par chaîne** : saisie ou import CSV, ou conversion du profil de vitesse du navire validé sur la page 2 (puissance mécanique répartie entre les chaînes ; géométrie H₂ calculée si disponible, sinon géométrie initiale). Le temps est en secondes, démarre à zéro, strictement croissant ; la puissance est en W ou kW (sélecteur d'unité). La première ligne contient des en-têtes `t,P` ; `temps_s,puissance_W` et `temps_s,puissance_kW` sont également acceptés avec l'unité correspondante. Exemple fourni :

   ```csv
   t,P
   0,0
   5,200
   10,880
   15,880
   20,200
   ```

4. Lancer les simulations pour tous les τ. Les tableaux de `main.py` sont répartis en quatre catégories : bilans énergétiques (Wh), dimensionnement (W, A, SoC %), asservissement (rad/s, %), temps de calcul (s). Les courbes (courant, tension, puissance, SoC, vitesse de rotation et erreur) sont regroupées séparément. Le mode réduit affiche aussi ses résidus énergétiques. Les données sont celles de `simulation.simuler` sans approximation par le modèle historique. Les courbes sont allégées à 6000 points au maximum pour l'affichage seulement ; les bilans utilisent les sorties complètes. Le CSV exporte les indicateurs comparatifs. Si une simulation échoue, l'étude multi-τ est interrompue ; corriger les entrées avant de relancer. Les résultats d'une étude autonome sont indépendants du calcul maritime.

### Utiliser les résultats de Stan dans la comparaison maritime

1. Page 2, axe Évolution technologique, choisir `MATLAB` (défaut). Dans l'axe Scénario énergie, ouvrir « Installation électrique du navire — paramètres MATLAB ». La référence forte puissance est préremplie, avec N = plafond(P_n / 880 kW), au minimum 1. Tous les paramètres électriques, mécaniques, de commande, N, puissance PAC brute nominale et rendement de recharge à quai sont modifiables. La référence est un jeu de paramètres de simulation maritime modifiable. Choisir le mode et les pas de simulation.
2. Pour tester la configuration de la page 2, valider l'étude puis charger ses paramètres sur la page 4. Cette dernière reste un espace d'essai indépendant ; enregistrer sa configuration puis sélectionner « Configuration enregistrée page 4 » dans le bloc énergie si l'on souhaite l'utiliser comme base de la page 2. Le profil de test page 4 n'est pas réutilisé dans l'étude maritime.
3. Valider à nouveau les paramètres après toute modification, puis lancer le dimensionnement ou l'étude complète. Pour conserver le prédimensionnement historique sans MATLAB, sélectionner explicitement `Historique (sans MATLAB)`. Aucun basculement automatique en cas d'erreur MATLAB.
4. Le programme convertit les vitesses du navire en puissance mécanique totale `P_B` via Holtrop et la chaîne hydrodynamique, puis divise cette demande par `N` pour simuler une chaîne. L'utilisation de la puissance DC de l'ancien modèle serait incorrecte : MATLAB calcule déjà les pertes du moteur/convertisseur. Le facteur historique 1,1 sur la puissance DC et la fenêtre de lissage historique ne sont pas réappliqués. MATLAB est relancé à chaque itération de masse–tirant d'eau nécessaire ; la configuration reste fixe et n'est pas dimensionnée automatiquement.
5. Page 3, le bilan utilise les énergies PAC, charge/décharge/nette batterie, parts énergétiques, SoC et puissances réels de Stan et `simulation.py`, agrégés sur `N` chaînes. Une part nette batterie peut être négative si celle-ci se recharge pendant le trajet. Ne pas confondre part nette batterie et part d'électricité à quai. Les capacités et puissances nominales installées sont utilisées pour la masse, les coûts et l'ACV (PAC : puissance déclarée ; batterie : intégrale de la tension à vide sur la capacité, `Q_Ah*(kappa_1+kappa_2/2)/1000` kWh par chaîne ; moteur : `C_n*Omega_n` W par chaîne). La marge batterie et le dimensionnement automatique `E_u` de l'ancien modèle ne s'appliquent pas en MATLAB. Les masses spécifiques, volumes et coûts unitaires restent ceux des scénarios technologiques de la page 2. Le coût fixe moteur est multiplié par `N`.

### Conventions du modèle dynamique

- Les N chaînes identiques partagent uniformément la puissance du moteur. La capacité nominale de batterie, la puissance nominale de la pile et les caractéristiques électriques sont définies pour chaque chaîne ; les auxiliaires et la distribution électrique complète sont hors périmètre.
- La consommation d’H₂ est obtenue en intégrant le débit massique de `consommation.hydrogene` à partir de la puissance brute de pile `P_pac(t)` et de la puissance nominale déclarée. Le modèle utilise la loi de rendement système du projet pour cette conversion.
- La recharge à quai rétablit l’énergie stockée initiale de la batterie : le déficit entre les SoC initial et final est calculé par intégration de la tension à vide et divisé par le rendement de recharge (100 % par défaut, modifiable). Un excédent de SoC final n'est pas crédité. Le LCC achète cette énergie au prix `prix_elec_quai` de chaque année ; `prix_elec_hydro` est réservé à la production d’H₂. Les coûts à quai et les parts énergétiques nettes sont donc des grandeurs distinctes.
- Le modèle mécanique utilise `P_prop = k_Q*Omega³`. Le script de validation `dynamique_pac/validation.py` permet de comparer les modèles transitoire et long trajet sur un profil commun.

### Référence de forte puissance

`dynamique_pac/parametres_maritimes.py` : par chaîne, 880 kW moteur, 1 MW PAC brute, 960 kWh batterie (1 000 Ah ; U_oc = 840 + 240 SoC V). Similitude à vitesse nominale et temps de commande inchangés : puissance, couple, inertie et frottement ×1000 ; tension et constante de couple ×20 ; courant ×50 ; résistances et inductances ×0,4. La capacité de batterie et les limites de courant sont des hypothèses indépendantes (charge 500 A, décharge 1 000 A ; PAC environ 1 598 A à 1 MW). Les paramètres sont ceux de la référence de simulation. Le nombre de chaînes est initialisé à partir de P_n et peut être modifié.

La puissance demandée à Stan est celle du moteur, sans rendement externe ni facteur historique 1,1 ajouté. Le modèle réduit fourni conserve ses propres pertes Joule et mécaniques ; son état `E_prop` est l'énergie utile de la charge hydrodynamique. `P_pac` est brute selon Stan. La loi de consommation existante décrit un rendement net pile + compresseur : la consommation d’H₂ est estimée en appliquant cette loi à la puissance simulée P_pac. La recharge au port est incluse dans le LCC uniquement.

### Premier lancement MATLAB et diagnostic

- Vérifier l’import de `matlab.engine` depuis le même Python que Streamlit. Le mode historique ne nécessite pas MATLAB.
- Page 4, utiliser les paramètres initiaux de Stan (préremplis à la première ouverture, avant de charger une configuration maritime) et son profil court en W pour un premier essai. Commencer par un seul τ (par exemple 5 s) et le mode `long_trajet`. Puis comparer avec `transitoire` sur le même profil. Ne pas utiliser directement le profil de 880 W pour valider la référence maritime de 880 kW.
- Le script `untitled2.m` est lancé automatiquement à chaque simulation après l’envoi des paramètres physiques. Il calcule la loi de charge mécanique et les gains de commande (convertisseur DC, courant moteur et vitesse). Il ne faut pas saisir ces gains dérivés une deuxième fois. Garder `C_max > C_n`, `J`, `f`, `epsilon`, les résistances, inductances et pulsations strictement positives pour que les réglages soient physiquement pertinents.
- En cas d’erreur de chargement, vérifier le dossier MATLAB choisi, les licences, la version Simulink compatible avec les fichiers SLX et les bibliothèques nécessaires. En cas de trajet non faisable, vérifier les tensions, courants, puissances, couples et limites de SoC ; ne pas exploiter les bilans incomplets.
- Si MATLAB affiche une erreur liée à `bdclose`, vérifier que Simulink est installé et accessible dans cette installation MATLAB.


## 10. Reproduire les graphiques de sensibilité

Depuis `Interface`, lancer :

```bash
python analyse_sensibilite/recalcul_sensibilite.py
```

Le script repart des bilans physiques historiques V16 fournis dans le dossier (231 cas et 84 partages imposés, sans MATLAB). Il reconstruit les anciens prix H₂, vérifie les valeurs 2027/2050 enregistrées, retire exactement leurs flux actualisés puis ajoute les nouveaux prix annuels (réseau 5 €/MWh, CAPEX du rapport, financement 5 %). Il ne refait pas le dimensionnement ; les émissions, la consommation, le fioul, la recharge à quai et les équipements du navire restent inchangés. Pour une nouvelle géométrie ou une nouvelle simulation MATLAB, refaire l'étude dans l'interface : ce script n'est pas un moteur générique de dimensionnement.

Référence : S3 50/50 en énergie, CF PV 15 %, éolien 25 %, fractions accessibles 76,10 % et 68,49 % (1 200 h équivalentes/an), prix centraux, pile/batterie probables, actualisation LCC 3,2 %, financement 5 %, CAPEX neutre. Axe groupé « Prix H₂ – électrolyseur » : optimiste 450→180 €/kW, 25 ans et maintenance 2,5 %/an ; pessimiste 450→360 €/kW, 15 ans et maintenance 7,5 %/an. Les bornes de durée et de maintenance constituent les hypothèses de l’analyse de sensibilité. Le CSV contient aussi les trois paramètres variés séparément. La sensibilité au taux LCC (1 à 10 %) garde r=5 %. L'axe climat ne change que les impacts ACV du mix, sans changer l'électricité économique ni le CF.

Les intervalles min/max sont les extrema des variations d'un seul axe par rapport à la référence (y compris les deux bornes de l'axe groupé), pas un intervalle probabiliste ni un scénario combinant tous les extrêmes. Le partage batterie est un test théorique imposé, hors interface ; douze points sans CO₂ évité ne sont pas tracés (12 parmi 84 configurations : porte-conteneurs et tanker LNG dès 20 % de batterie parmi les valeurs testées, chalutier dès 75 %). Un coût non défini n'est pas un verdict de non-faisabilité technique. Les résultats de partage imposé sont calculés à partir des bilans de référence historiques. Les graphiques de prix 2027–2050 contiennent les trois marchés × trois trajectoires de CAPEX, en gardant vie, maintenance, CF et décotes de référence ; les plages ombrées sont les min–max de ces choix. Les prix de MGO sont les séries existantes du projet incluant ses hypothèses de carbone et de pénalité FuelEU, et non le prix brut du carburant. Le dossier `resultats_V18/` contient les CSV et figures PNG/SVG.

Les résultats économiques sont exprimés en euros constants. Les graphiques décrivent la variation du coût d’abattement autour du scénario de référence.
