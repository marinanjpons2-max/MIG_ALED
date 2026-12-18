"""Calcul des coûts. Les capacités des réservoirs sont converties explicitement."""
from math import isfinite
from maintenance import cout_intervention, cout_annuel_maintenance
from parametres import parametre_production
from scenarios_energie import capex_scenario
CONSO_ELECTROLYSE = parametre_production('conso_electrolyse_kwh_kg')
CONSO_LIQUEFACTION = parametre_production('conso_liquefaction_kwh_kg')

# Densités nominales du liquide (kg/m³), ABS, Hydrogen as Marine Fuel, tableau 2.
# PCI (kWh/kg) identiques à ceux utilisés par coef dans liens.py.
CARBURANTS = {'H': (70.8, 33.3), 'F': (900.0, 12.0)}


def cout_reservoir_par_kwh(cout_m3, carburant):
    """Convertit €/m³ de liquide stockable en €/kWh PCI de capacité."""
    rho, pci = CARBURANTS[carburant]
    if not isfinite(cout_m3) or cout_m3 < 0:
        raise ValueError('Coût volumique non négatif et fini requis.')
    return cout_m3 / (rho * pci)


def composant_reservoir(masse_stockable_kg, cout_m3, carburant):
    """Adaptateur pour CalculateurLCC. Masse avec marge de sécurité déjà incluse.
    Le volume est celui du liquide, pas celui de l'enveloppe extérieure.
    Ne pas multiplier une seconde fois par la marge de sécurité.
    """
    rho, pci = CARBURANTS[carburant]
    if not isfinite(masse_stockable_kg) or masse_stockable_kg < 0:
        raise ValueError('Masse stockable non négative et finie requise.')
    cout_kwh = cout_reservoir_par_kwh(cout_m3, carburant)
    return {'nom': 'Réservoir H2 liquide' if carburant == 'H' else 'Réservoir fioul',
            'capacite': masse_stockable_kg * pci,
            'cout_unitaire': cout_kwh,
            'volume_liquide_m3': masse_stockable_kg / rho,
            'unite_capacite': 'kWh PCI', 'unite_cout_unitaire': '€/kWh PCI'}


def cout_moteur(puissance_kw, cout_fixe, cout_unitaire):
    """Coût d'achat d'un moteur individuel en euros (puissance en kW)."""
    if not all(isfinite(x) and x >= 0 for x in (puissance_kw, cout_fixe, cout_unitaire)):
        raise ValueError('Puissance et coûts moteur non négatifs et finis requis.')
    return cout_fixe + cout_unitaire * puissance_kw


def cout_achat_composant(comp):
    """Un coût fixe optionnel ; zéro pour les autres composants."""
    return cout_moteur(comp['capacite'], comp.get('cout_fixe', 0.0), comp['cout_unitaire'])


def composant_moteur(puissance_kw, scenario, carburant):
    """Prépare un moteur individuel pour LCC ou le calcul diesel.
    Pour plusieurs moteurs, créer un composant par moteur avec sa puissance.
    """
    if carburant not in ('H', 'F'):
        raise ValueError('Carburant moteur attendu : H ou F.')
    suffixe = 'elec' if carburant == 'H' else 'F'
    comp = {'nom': 'Moteur électrique' if carburant == 'H' else 'Moteur thermique',
            'capacite': puissance_kw, 'cout_unitaire': scenario['cout_uni_moteur_'+suffixe],
            'cout_fixe': scenario['cout_fixe_moteur_'+suffixe],
            'unite_capacite': 'kW', 'unite_cout_unitaire': '€/kW'}
    cout_achat_composant(comp)  # validation des unités numériques
    return comp


class CalculateurLCC:
    def __init__(self, navire, carburant, composants, taux_i=0.05, prix_elec_kwh=0.05, duree_vie_usine=20, facteur_charge=7500/8760, capex_electrolyseur_kw=450., maintenance_electrolyseur_fraction=.05, duree_vie_liquefacteur=20.):
        self.navire = navire
        self.carburant = carburant
        self.composants = composants
        if not isfinite(taux_i) or taux_i < 0:
            raise ValueError("Taux réel de financement non négatif et fini requis.")
        self.i = taux_i
        self.prix_elec = prix_elec_kwh
        self.t = duree_vie_usine
        if not all(isfinite(x) and x >= 0 for x in (capex_electrolyseur_kw, maintenance_electrolyseur_fraction)) or maintenance_electrolyseur_fraction>1:
            raise ValueError('CAPEX et maintenance électrolyseur invalides.')
        if not all(isfinite(x) and x>0 for x in (duree_vie_usine,duree_vie_liquefacteur)):
            raise ValueError('Durées de vie usine strictement positives.')
        self.capex_electrolyseur_kw = capex_electrolyseur_kw
        self.maintenance_electrolyseur_fraction = maintenance_electrolyseur_fraction
        self.duree_vie_liquefacteur = duree_vie_liquefacteur
        if not isfinite(facteur_charge) or not 0 < facteur_charge <= 1:
            raise ValueError('Facteur de charge de l’électrolyseur : ]0, 1].')
        self.cf = facteur_charge
        self.heures_electrolyse = 8760 * self.cf
        self.lhv_kwh_kg = 33.33  # 120 MJ/kg / 3.6

    # Étape 1 : Calculer le facteur de recouvrement de capital (crf)
    def calculer_crf(self, t):
        if t <= 0 or self.i < 0:
            raise ValueError("Durée ou taux invalide")
        return 1/t if self.i == 0 else (self.i * (1 + self.i)**t) / ((1 + self.i)**t - 1)


    # Étape 2 : Calculer le coût de l'hydrogène seul (Cf en €/kWh)
    def calculer_prix_h2_par_kwh(self, type_h2="eLH2", couleur_h2="vert", prix_gaz_kwh=0.035, prix_co2_tonne=0.0):
        crf = self.calculer_crf(self.t)
        heures_par_an = self.heures_electrolyse
        # Convention V9 maintenue : liquéfaction synchronisée avec électrolyse.
        jours_par_an = 365 * self.cf

        # --- PARTIE A : PRODUCTION DE L'HYDROGÈNE GAZEUX (selon la couleur) ---
        if couleur_h2 == "vert":
            conso_elec_electrolyse = CONSO_ELECTROLYSE  # kWh / kg H2
            capex_electrolyseur_kw = self.capex_electrolyseur_kw # € / kW
            opex_electrolyseur_pct = self.maintenance_electrolyseur_fraction

            cout_annuel_kw = capex_electrolyseur_kw * (crf + opex_electrolyseur_pct)
            kg_par_kw_an = heures_par_an / conso_elec_electrolyse
            cout_elec_electrolyse_kg = conso_elec_electrolyse * self.prix_elec
            cout_fixe_electrolyse_kg = cout_annuel_kw / kg_par_kw_an
            cout_production_kg = cout_elec_electrolyse_kg + cout_fixe_electrolyse_kg

        elif couleur_h2 == "gris":
            # Vaporeformage (SMR) : gaz naturel + CAPEX/OPEX usine (~0.35 €/kg) + taxe CO2 éventuelle
            conso_gaz_kwh_kg = 45.0
            cout_usine_smr_kg = 0.35
            emissions_co2_kg = 10.0  # 10 kg CO2 par kg H2
            cout_co2_kg = (emissions_co2_kg / 1000.0) * prix_co2_tonne
            cout_production_kg = (conso_gaz_kwh_kg * prix_gaz_kwh) + cout_usine_smr_kg + cout_co2_kg

        elif couleur_h2 == "bleu":
            # SMR + Capture et Stockage de CO2 (CCS) : un peu plus de gaz, CAPEX/OPEX plus élevé (~0.85 €/kg)
            conso_gaz_kwh_kg = 50.0
            cout_usine_ccs_kg = 0.85
            emissions_co2_kg = 1.0   # ~90% du CO2 est capturé
            cout_co2_kg = (emissions_co2_kg / 1000.0) * prix_co2_tonne
            cout_production_kg = (conso_gaz_kwh_kg * prix_gaz_kwh) + cout_usine_ccs_kg + cout_co2_kg

        # --- PARTIE B : LIQUEFACTION uniquement ---
        if type_h2 != "eLH2":
            raise ValueError("Seul le stockage d’hydrogène liquide (eLH2) est modélisé.")
        conso_elec_cond = CONSO_LIQUEFACTION
        capex_cond_kg_jour = 2100.0

        opex_cond_pct = 0.04
        cout_annuel_cond = capex_cond_kg_jour * (self.calculer_crf(self.duree_vie_liquefacteur) + opex_cond_pct)
        cout_equip_cond_kg = cout_annuel_cond / jours_par_an
        cout_cond_kg = (conso_elec_cond * self.prix_elec) + cout_equip_cond_kg

        # --- TOTAL EN €/kWh ---
        prix_total_par_kg = cout_production_kg + cout_cond_kg
        self.detail_prix_h2 = {'cout_production_gazeux_eur_kg':cout_production_kg,
                              'cout_liquefaction_eur_kg':cout_cond_kg,
                              'cout_elec_liquefaction_eur_kg':conso_elec_cond*self.prix_elec,
                              'cout_fixe_liquefaction_eur_kg':cout_equip_cond_kg,
                              'prix_h2_eur_kg':prix_total_par_kg,
                              'facteur_charge':self.cf,
                              'heures_electrolyse':heures_par_an, 'prix_electricite_hydro_eur_kwh':self.prix_elec, 'capex_electrolyseur_kw':self.capex_electrolyseur_kw, 'vie_electrolyseur_ans':self.t, 'maintenance_electrolyseur_fraction':self.maintenance_electrolyseur_fraction, 'taux_financement_h2':self.i}
        if couleur_h2 == 'vert':
            self.detail_prix_h2.update(cout_elec_electrolyse_eur_kg=cout_elec_electrolyse_kg,
                                       cout_fixe_electrolyse_eur_kg=cout_fixe_electrolyse_kg)
        return prix_total_par_kg / self.lhv_kwh_kg
    

    # Étape 3 : Calculer les couts d'investissement à bord (LCCcapex)
    def calculer_capex_annuel(self):
        # On calcule le CRF spécifique à la durée de vie du navire
        crf_navire = self.calculer_crf(self.navire['duree_vie'])

        tec = 0.0
        cout_remplacements = 0.0
        valeur_revente = 0.0

        for comp in self.composants:
            cout_achat = cout_achat_composant(comp)
            tec += cout_achat
            cout_remplacements += comp.get("nb_remplacements", 0) * cout_achat * crf_navire
            valeur_revente += comp.get("valeur_recyclage", 0.0)

        # Équation (4)
        lcc_capex = (tec * crf_navire) + cout_remplacements - valeur_revente
        return lcc_capex


    # Étape 4a : Cout annuel du carburant
    def calculer_opex_carburant(self, rendement_global, type_h2="eLH2", couleur_h2="vert", part_pilote=0.0, prix_mgo_kwh=0.059):
        energie_utile_kwh = self.navire["energie_annuelle_kwh"]

        # Consommation totale de carburant fc (en kWh d'énergie brute)
        # Plus le rendement est bas, plus il faut consommer de carburant
        fc_totale_kwh = energie_utile_kwh / rendement_global

        # Répartition entre l'hydrogène et l'éventuel carburant pilote (MGO)
        fc_h2_kwh = fc_totale_kwh * (1 - part_pilote)
        fc_mgo_kwh = fc_totale_kwh * part_pilote

        # Prix du kWh d'hydrogène (calculé à l'étape 2)
        prix_h2_kwh = self.calculer_prix_h2_par_kwh(type_h2, couleur_h2=couleur_h2)

        # Équation (5) : LCC_Fuel_OPEX = C_F * fc
        lcc_fuel_opex = (fc_h2_kwh * prix_h2_kwh) + (fc_mgo_kwh * prix_mgo_kwh)
        return lcc_fuel_opex

    # Étape 4b : Coûts annuels hors carburant (Équation 6)
    def calculer_opex_maintenance(self, consommables=None):
        """
        consommables : liste optionnelle de dictionnaires, ex:
                       [{"nom": "Urée", "prix_unitaire": 0.5, "quantite_annuelle": 10000}]
                       (None ou vide pour une pile à combustible PEMFC)
        """
        # C_M : Frais de maintenance annuels (% du CAPEX de chaque composant)
        cout_maintenance = 0.0
        for comp in self.composants:
            cout_achat = cout_achat_composant(comp)
            opex_pct = comp.get("opex_pct", 0.0)
            cout_maintenance += cout_achat * opex_pct

        # Somme des consommables (C_C,x * N_c,x) : huile, urée pour SCR...
        cout_consommables = 0.0
        if consommables:
            for cons in consommables:
                cout_consommables += cons["prix_unitaire"] * cons["quantite_annuelle"]

        # Équation (6)
        lcc_non_fuel_opex = cout_consommables + cout_maintenance
        return lcc_non_fuel_opex
    
    # Étape 5 : Coût global par kWh utile
    def calculer_cout_par_kwh(self, rendement_global, type_h2="eLH2", couleur_h2="vert"):
        total_annuel = (
            self.calculer_capex_annuel()
            + self.calculer_opex_carburant(rendement_global, type_h2=type_h2, couleur_h2=couleur_h2)
            + self.calculer_opex_maintenance()
        )
        return total_annuel / self.navire['energie_annuelle_kwh']



def calculer_flux_etude(navire, scenario, dim, carburant):
    """Coûts de l'étude, sans seconde application des rendements.
    Flux réels : achat initial à t=0 ; remplacements aux dates d'usure ;
    OPEX en fin d'année (dernière année proratisée). Aucun CAPEX annualisé ajouté.
    """
    from math import ceil, isclose
    from parametres import COL_PRIX_BAT_PILE, COL_PRIX_VOLUME
    if carburant not in ('H','F'):
        raise ValueError('Carburant inconnu')
    T, heures = navire['T_vie'], navire['t_util']
    taux = scenario['taux_actualisation']
    if T <= 0 or heures <= 0 or taux < 0: raise ValueError('Durées ou taux invalides')
    refs = scenario['composants']; H = carburant == 'H'
    avert = []
    def ajouter(comp, ligne):
        r = refs[ligne]
        comp['nom'] = ligne
        comp['vie_h'] = r.get('Durée de vie(en h)')
        if comp['vie_h'] is not None and comp['vie_h'] <= 0: raise ValueError('Durée de vie non positive : '+ligne)
        maintenance = next((v for k,v in r.items() if k.startswith('Prix maintenance')),None)
        freq = next((v for k,v in r.items() if k.startswith('Intervalle maintenance')),None)
        if ligne == 'coque de bateau':
            comp['maintenance_annuelle'] = 0.
        elif maintenance is None or freq is None:
            avert.append(ligne+' : maintenance non chiffrée (prix ou intervalle absent du CSV).')
            comp['maintenance_annuelle'] = 0.
        else:
            comp['maintenance_annuelle'] = cout_annuel_maintenance(cout_intervention(ligne, comp['capacite'], maintenance), freq)
            comp['maintenance_intervention'] = cout_intervention(ligne, comp['capacite'], maintenance)
            comp['intervalle_maintenance_ans'] = freq
        if r.get('prix recyclage(e/kg)') is not None:
            avert.append(ligne+' : recyclage exclu de l’économie (convention de signe et calendrier à confirmer).')
        comp['achat'] = cout_achat_composant(comp)
        return comp
    composants=[]
    if H:
        for ligne,cle in [(scenario['choix_pile'],'Kwpile_Paul'),(scenario['choix_batterie'],'Kwhbatterie_Paul')]:
            composants.append(ajouter({'capacite':dim[cle], 'cout_unitaire':refs[ligne][COL_PRIX_BAT_PILE]},ligne))
    moteur = 'Moteur électrique' if H else scenario['choix_moteur_thermique']
    p = dim['Puissance moteur hydrogène [kW]' if H else 'Puissance moteur diesel [kW]']
    comp_moteur=composant_moteur(p,scenario,carburant)
    # N moteurs identiques : puissance totale et N coûts fixes, sans double comptage.
    if H:
        comp_moteur['nombre_moteurs']=dim.get('nombre_moteurs_H',1)
        comp_moteur['cout_fixe'] *= comp_moteur['nombre_moteurs']
    composants.append(ajouter(comp_moteur,moteur))
    reservoir = 'Réservoir H2 liquide' if H else 'Réservoir fioul'
    composants.append(ajouter(composant_reservoir(dim['kg_réservoir_'+carburant+'_Paul'],scenario['cout_uni_reservoir_'+carburant],carburant),reservoir))
    # Même coque initiale pour les deux alternatives : convention explicite, pas de construction supplémentaire.
    composants.append(ajouter({'capacite':navire['v_tot'], 'cout_unitaire':refs['coque de bateau'][COL_PRIX_VOLUME]},'coque de bateau'))
    avert.append('Maintenance : intervalles en années calendaires ; coûts annuels moyens (coût intervention / intervalle). Moteurs : extrapolation de révisions marines ; maintenance de coque exclue pour les deux alternatives.')
    initial = sum(c['achat'] for c in composants)
    maint = sum(c['maintenance_annuelle'] for c in composants)
    # Les rendements sont déjà incorporés aux puissances chimiques de main.
    energie_chim = dim['Pmoy_'+carburant]*heures
    energie_utile = dim['Pmoy_mecanique_'+carburant]*heures
    if energie_utile <= 0: raise ValueError('Énergie mécanique utile non positive')
    if H and scenario['part_mgo'] != 0:
        raise ValueError('part_mgo doit rester nulle pour la PEMFC : aucun modèle de carburant pilote couplé à l’ACV.')
    if H:
        from parametres import facteur_charge_production
        mix = scenario['scenario_acv']
        cf = facteur_charge_production(mix, **{k:scenario.get(k) for k in ('cf_photovoltaique','cf_eolien','part_surplus_photovoltaique','part_surplus_eolien')})
        if 'facteur_charge' in scenario and not isclose(scenario['facteur_charge'],cf):
            raise ValueError('Incohérence facteur de charge calculé / scénario.')
        avert.append('Électrolyse : {:.1%} ({:.0f} h équivalentes/an). Liquéfacteur au même facteur de charge et tarif ; pas de stockage tampon ni simulation horaire des surplus.'.format(cf,8760*cf))
        # La masse H2 de main inclut déjà la stratégie pile/batterie.
        # kWh achetés au port, et non décharge brute ou recharge par la PAC en navigation.
        e_quai_trajet=float(dim['bilan_pile_batterie']['energie_quai_trajet_kwh'])
        if not isfinite(e_quai_trajet) or e_quai_trajet<0 or dim['duree_trajet_h']<=0: raise ValueError('Énergie à quai ou durée de trajet invalide.')
        quai = e_quai_trajet*heures/dim['duree_trajet_h']
    else: quai = 0.
    def prix(cle, an):
        from parametres import prix_annuel
        return prix_annuel(scenario[cle],an,2050 if cle=='prix_mgo' else None)
    flux=[]; remplacements=[]
    for comp in composants:
        d = comp['vie_h']
        if d is None or comp['achat']==0: continue
        # Aucun remplacement au moment exact de fin de vie.
        n = max(0,ceil(T*heures/d)-1)
        if n>10000: raise ValueError('Nombre de remplacements excessif : '+comp['nom'])
        for j in range(1,n+1):
            remplacements.append({'temps':j*d/heures,'cout':comp['achat'],'nom':comp['nom']})
    for i in range(ceil(T)):
        fraction=min(1.,T-i); an=scenario['annee_mise_service']+i
        # Le prix MGO source est en €/MWh PCI.
        prix_f=prix('prix_mgo',an)/1000
        prix_h=None; detail_h={}
        if H:
            modele=CalculateurLCC({'duree_vie':T},None,[],taux_i=scenario.get('taux_financement_h2',parametre_production('taux_financement_h2_reel')),prix_elec_kwh=prix('prix_elec_hydro',an),duree_vie_usine=scenario['vie_usine'],facteur_charge=cf, capex_electrolyseur_kw=capex_scenario(scenario,an), maintenance_electrolyseur_fraction=scenario.get('maintenance_electrolyseur_fraction',parametre_production('maintenance_electrolyseur_fraction')), duree_vie_liquefacteur=parametre_production('vie_liquefacteur'))
            # Harmoniser le PCI avec coef et main, sans changer les hypothèses du modèle de production.
            modele.lhv_kwh_kg=33.3
            prix_h=modele.calculer_prix_h2_par_kwh()
            detail_h=modele.detail_prix_h2
        opex_f=0. if H else energie_chim*prix_f*fraction
        opex_h=energie_chim*prix_h*fraction if H else 0.
        opex_q=quai*prix('prix_elec_quai',an)*fraction if H else 0.
        opex_m=maint*fraction
        repl=sum(r['cout'] for r in remplacements if i < r['temps'] <= i+fraction)
        flux.append({'annee':an,'temps':i+fraction,'fraction':fraction,'prix_h2':prix_h,'prix_mgo':prix_f,'opex_fioul':opex_f,'opex_hydrogene':opex_h,'opex_electricite_quai':opex_q,'energie_quai_kwh':quai*fraction,'prix_electricite_quai_eur_kwh':prix('prix_elec_quai',an) if H else None,'opex_maint':opex_m,'remplacements':repl,'total_annuel':opex_f+opex_h+opex_q+opex_m+repl,'energie_utile':energie_utile*fraction, **detail_h})
    pv_capex=initial+sum(r['cout']/(1+taux)**r['temps'] for r in remplacements)
    annuite=sum(f['fraction']/(1+taux)**f['temps'] for f in flux)
    pv_opex=sum((f['total_annuel']-f['remplacements'])/(1+taux)**f['temps'] for f in flux)
    pv_utile=sum(f['energie_utile']/(1+taux)**f['temps'] for f in flux)
    return {'duree_vie':T,'capex_initial':initial,'capex_annuel':pv_capex/annuite,'capex_actualise':pv_capex,'opex_fioul':[f['opex_fioul'] for f in flux], 'opex_hydrogene':[f['opex_hydrogene'] for f in flux], 'opex_electricite_quai':[f['opex_electricite_quai'] for f in flux], 'opex_maint':[f['opex_maint'] for f in flux], 'prix_h2':[f['prix_h2'] for f in flux], 'cout_kwh':(pv_capex+pv_opex)/pv_utile,'total_annuel':[f['total_annuel'] for f in flux],'flux':flux,'remplacements':remplacements,'composants':composants,'avertissements':avert,'energie_quai_annuelle':quai}
