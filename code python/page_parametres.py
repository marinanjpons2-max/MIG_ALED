"""Page 2 : hypothèses, validation et lancement de l’étude."""
import copy
import hashlib
import math
import pandas as pd
import streamlit as st
from liens import utilisateur, UNITES_COUTS, dimensionner_etude, calculer_etude
from parametres import (NOMS_NAVIRE, references_navires, references_scenarios, nombre, volume_total,
                        profil_reference, lire_profil, lire_prix, prix_reference,
                        COL_PRIX_BAT_PILE, COL_PRIX_MOTEUR, COL_PRIX_FIXE_MOTEUR, COL_PRIX_VOLUME, VITESSES)
from LCC import cout_reservoir_par_kwh, CONSO_ELECTROLYSE, CONSO_LIQUEFACTION
from interface import NOMS_MIX_ACV, BLOCS
from dynamique_pac.parametres_maritimes import configuration_reference
from dynamique_pac.raccord import verifier_configuration, capacite_batterie_nominale_kwh
from page_dynamique import GROUPES
from scenarios_energie import (TRAJECTOIRES_CAPEX, SCENARIOS_DECOTE, jalons_capex, capex_annuel,
                              jalons_decote, prix_hydro_reference, texte_serie)
from parametres import CHOIX_CRE, PRIX_CRE_DEFAUT, facteur_charge_production, parametre_production, lire_prix_electrique

LABELS = {'L':'Longueur à la flottaison (m)', 'B':'Largeur à la flottaison (m)',
          'T_A':'Tirant d’eau arrière (m)', 'T_F':'Tirant d’eau avant (m)',
          'volume':'Volume de carène (m³)', 'lcb':'Centre de carène (% de L)',
          'T_vie':'Durée de vie du navire (années)', 't_util':'Utilisation annuelle (h/an)',
          'h_tot':'Hauteur totale de coque (m)', 'm_vol':'Masse volumique de coque (kg/m³)',
          'A_BT':'Aire du bulbe (m²)', 'h_B':'Hauteur du centre du bulbe (m)',
          'A_T':'Aire du tableau arrière (m²)', 'C_stern':'Coefficient de forme arrière',
          'd_thruster':'Diamètre propulseur transversal (m)', 'C_BTO':'Coefficient C_BTO',
          'k_S':'Rugosité (m)', 'C_M':'Coefficient maître-couple', 'C_WP':'Coefficient de flottaison',
          'S':'Surface mouillée (m²)', 'i_E':'Demi-angle d’entrée (°)'}


def afficher():
    st.title('Paramétrage de l’étude')
    refs, scenarios = references_navires(), references_scenarios()
    ss = st.session_state
    if 'brouillon_etude' not in ss:
        ss['brouillon_etude'] = {}
    if 'generation_etude' not in ss:
        ss['generation_etude'] = 0
    if st.button('Réinitialiser toute l’étude'):
        ss['brouillon_etude'] = {}
        ss['generation_etude'] += 1
        for k in ('navire','scenario','resultats','navir_H2','etude_validee'):
            ss.pop(k, None)
    memo = ss['brouillon_etude']
    prefix = 'p2_{}_'.format(ss['generation_etude'])
    erreurs = []
    manquants = []

    def widget(ident, constructeur, label, default, **kwargs):
        key = prefix + ident
        if key not in ss:
            ss[key] = memo.get(ident, default)
        v = constructeur(label, key=key, **kwargs)
        memo[ident] = v
        return v

    def choix(ident, label, options, default=None, **kwargs):
        return widget(ident, st.selectbox, label, default if default is not None else options[0], options=options, **kwargs)

    def champ(ident, label, default, required=False, nonnegative=False, help=None):
        valeur = widget(ident, st.text_input, label, '' if default is None else str(default), help=help)
        try:
            n = nombre(valeur)
            if n is None and required:
                manquants.append(label)
            if n is not None and nonnegative and n < 0:
                raise ValueError('valeur négative')
            return n
        except ValueError:
            erreurs.append(label + ' : nombre invalide.')
            return None

    scenario = {'composants': {}}
    niveaux = {
        '-': '− : technologie actuelle, sans évolution',
        '': 'Évolution probable, dans la continuité sans rupture',
        '+': '+ : évolution ambitieuse',
    }

    def libelle_evolution(ligne):
        niveau = ligne[-1] if ligne.endswith((' +', ' -')) else ''
        return niveaux[niveau]

    def afficher_composant(ligne, titre=None, suffix_widget=''):
        with st.expander(titre or ligne + ' — caractéristiques spécifiques', expanded=False):
            valeurs = {}
            for col, raw in scenarios[ligne].items():
                # Une cellule vide n'est pas applicable : ni champ ni valeur inventée.
                if ligne == 'coque de bateau' and 'maintenance' in col.lower():
                    continue
                if not str(raw).strip():
                    continue
                default = nombre(raw)
                label = col
                if col.startswith("Prix maintenance"):
                    label = "Maintenance (€/kW installé par intervention)" if ligne.startswith("Moteur") else "Coût de maintenance par intervention (€)"
                if col.startswith("Intervalle maintenance"): label="Temps entre deux maintenances (années calendaires)"
                if col.startswith('Poids') and ligne.startswith('Pile'): label='Masse spécifique de pile (kg/kW)'
                if col.startswith('Volume') and ligne.startswith('Pile'): label='Volume spécifique de pile (m³/kW)'
                if col.startswith('Volume') and ligne.startswith('Batterie'): label='Volume spécifique de batterie (m³/kWh)'
                if col.startswith('Volume') and ligne.startswith('Moteur'): label='Volume spécifique de moteur (m³/kW)'
                if col == COL_PRIX_BAT_PILE and ligne.startswith('Pile'): label='Prix unitaire pile (€/kW)'
                if col == COL_PRIX_BAT_PILE and ligne.startswith('Batterie'): label='Prix unitaire batterie (€/kWh)'
                if col == COL_PRIX_VOLUME and ligne.startswith('Réservoir'): label='Coût unitaire réservoir (€/m³ de liquide stockable)'
                if col == COL_PRIX_MOTEUR: label='Coût unitaire moteur (€/kW)'
                if col == COL_PRIX_FIXE_MOTEUR: label='Coût fixe moteur (€)'
                if col.startswith('Volume') and ligne.startswith('Réservoir'): label='Volume (valeur de référence hors calcul)'
                valeurs[col] = champ('comp_'+ligne+suffix_widget+'_'+col,label,default,required=True,nonnegative=not col.startswith('prix recyclage'))
                if col.startswith('Durée de vie') and valeurs[col] is not None and valeurs[col] <= 0: erreurs.append(ligne+' : durée de vie strictement positive.')
                if col.startswith('Rendement') and valeurs[col] is not None and not 0 < valeurs[col] <= 100: erreurs.append(ligne+' : rendement entre 0 et 100 % (strictement positif).')
            scenario['composants'][ligne] = valeurs

    with st.container():
        st.header('1. Paramètres du bateau')
        with st.expander('Navire de référence et caractéristiques principales', expanded=True):
            nom = choix('nom', 'Navire de référence', list(refs), format_func=lambda n: NOMS_NAVIRE.get(n,n))
            ref = copy.deepcopy(refs[nom])
            if nom == 'tanker_lng' and all(v is None for v in ref.values()):
                st.warning('Sélectionner un navire disposant de caractéristiques de référence ou renseigner les paramètres géométriques.')
            ident = 'nav_' + nom + '_' 
            navire = {'nom':nom}
            for k in utilisateur[0]:
                navire[k] = champ(ident+k, LABELS[k], ref.get(k), required=True, nonnegative=k!='lcb')
        with st.expander('Géométrie avancée et volume total', expanded=False):
            defaults = {'d_thruster':0., 'C_BTO':0.003, 'k_S':150e-6}
            for k in utilisateur[1]+['C_M','C_WP','S','i_E']:
                val = ref.get(k)
                if val is None and k in defaults:
                    val = defaults[k]
                navire[k] = champ(ident+k, LABELS[k], val, required=k in ['A_BT','h_B','A_T','C_stern','C_M','C_WP','S','i_E'], nonnegative=k!='C_stern')
            navire['P_n'] = ref.get('P_n')
            st.write('Puissance nominale de référence P_n (W, non modifiable) :', navire['P_n'] if navire['P_n'] is not None else 'Non renseignée')
            if navire['P_n'] is None:
                manquants.append('P_n (référence)')
            try:
                navire['v_tot'] = volume_total(*(navire[k] for k in ('L','B','volume','h_tot','T_A','T_F')))
            except ValueError as e:
                navire['v_tot'] = None
                erreurs.append(str(e))
            st.write('Volume total recalculé v_tot (m³) :', navire['v_tot'] if navire['v_tot'] is not None else 'Non calculable')
            if navire['T_vie'] is not None and navire['T_vie'] <= 0: erreurs.append('T_vie doit être positive.')
            if navire['t_util'] is not None and not 0 < navire['t_util'] <= 8760: erreurs.append('t_util doit être entre 0 et 8760 h/an (strictement positif).')
            if navire['m_vol'] is not None and navire['m_vol'] <= 0: erreurs.append('m_vol doit être positive.')
            for k in ('C_M','C_WP'):
                if navire[k] is not None and not 0 < navire[k] <= 1: erreurs.append(k+' doit appartenir à ]0,1].')
            navire['geo'] = {k:navire[k] for k in ['L','B','T_A','T_F','volume','lcb','C_M','C_WP','A_BT','h_B','A_T','C_stern','S','i_E','d_thruster','C_BTO','k_S']}
            navire['prop'] = {'P_n':navire['P_n']}
        with st.expander('Profil de vitesse et marges', expanded=False):
            mode = choix('profil_mode_'+nom, 'Source du profil', ['Référence','Personnalisé','Aléatoire (démonstration)'])
            p = profil_reference(nom)
            texte_profil = None
            if mode == 'Personnalisé':
                upload = st.file_uploader('Importer un CSV (secondes, m/s)', type=['csv'], key=prefix+ident+'profil_upload')
                if upload is not None:
                    try:
                        memo[ident+'profil_custom'] = upload.getvalue().decode('utf-8-sig')
                    except UnicodeError: erreurs.append('Le profil doit être encodé en UTF-8.')
                texte_profil = memo.get(ident+'profil_custom')
                if not texte_profil: manquants.append('Profil personnalisé')
            elif mode == 'Aléatoire (démonstration)':
                p = VITESSES / 'profil_vitesse_aleatoire.csv'
                st.warning('Profil aléatoire de démonstration, non représentatif du navire sélectionné.')
                texte_profil = p.read_text(encoding='utf-8-sig')
                st.write('Fichier : '+p.name)
            elif p is None:
                st.warning('Aucun profil de référence pour ce navire. Importer un profil ou sélectionner explicitement le profil aléatoire de démonstration.')
                manquants.append('Profil de vitesse')
            else:
                st.write('Fichier : '+p.name)
                texte_profil = p.read_text(encoding='utf-8-sig')
            navire.update(t=None,v=None,duree_trajet=None,source_profil=mode)
            if texte_profil:
                diag = {}
                # Fusion automatique en mémoire ; fichiers sources inchangés.
                try:
                    navire['t'], navire['v'] = lire_profil(texte_profil, diag, True)
                    navire['duree_trajet'] = (navire['t'][-1]-navire['t'][0])/3600
                    navire['diagnostics_profil'] = diag
                    # Limiter uniquement le rendu, pas les tableaux transmis au calcul.
                    n = len(navire['t'])
                    pas_affichage = max(1, (n+9999)//10000)
                    indices = list(range(0,n,pas_affichage))
                    if indices[-1] != n-1: indices.append(n-1)
                    st.line_chart(pd.DataFrame({'Vitesse (m/s)':[navire['v'][i] for i in indices]}, index=pd.Index([navire['t'][i] for i in indices], name='Temps (s)')))
                    st.write('Durée du trajet : {:.4f} h'.format(navire['duree_trajet']))
                    if diag['doublons']:
                        st.warning('{} lignes dupliquées fusionnées, dont {} groupes de vitesses divergentes. CSV original inchangé.'.format(diag['doublons'],diag['groupes_divergents']))
                    if diag['interruptions']:
                        st.warning('{} intervalles dépassent 10 fois le pas médian. Les vitesses manquantes ne sont pas reconstruites ; vérifier ces interruptions avant le dimensionnement.'.format(diag['interruptions']))
                except ValueError as e:
                    erreurs.append('Profil : '+str(e))
            for k, label, val in [('marge_secu','Marge de sécurité des stockages (%)',25),('marge_batterie','Marge de sécurité de la batterie (%) — modèle historique',10)]:
                x=champ(k,label,val,True,True)
                navire[k] = None if x is None else x/100
            navire['fenetre_lissage_s'] = champ('fenetre_lissage_s','Fenêtre de lissage de la pile (s) — modèle historique',60,True,True,
                                               help="Adapter au pas du profil et aux variations de puissance. "
                                                    "Trop courte, la pile suit la demande et la capacité batterie peut être nulle ; "
                                                    "trop longue, la batterie compense plus longtemps et son dimensionnement peut devenir excessif. "
                                                    "Tester plusieurs valeurs ; voir le mode d’emploi. Sans effet en mode MATLAB.")
            if navire['fenetre_lissage_s'] is not None and navire['fenetre_lissage_s'] <= 0: erreurs.append('Fenêtre de lissage strictement positive requise.')
        afficher_composant('coque de bateau', 'Coque — coût de construction')
    st.divider()
    with st.container():
        st.header('2. Évolution technologique')
        with st.expander('Modèle de calcul PAC – batterie', expanded=True):
            methode = choix('methode_hybride','Origine du bilan énergétique',['MATLAB','Historique (sans MATLAB)'],'MATLAB')
            scenario['methode_hybride'] = methode
            if methode != 'MATLAB':
                st.write('Pré-dimensionnement historique par moyenne glissante (sans MATLAB).')

        choix_bat = choix('bat','Batterie — niveau d’évolution', ['Batterie -','Batterie','Batterie +'], 'Batterie', format_func=libelle_evolution)
        afficher_composant(choix_bat, 'Batterie — caractéristiques spécifiques')
        choix_pile = choix('pile','Pile à combustible — niveau d’évolution', ['Pile -','Pile','Pile +'], 'Pile', format_func=libelle_evolution)
        afficher_composant(choix_pile, 'Pile à combustible — caractéristiques spécifiques')
        niveau_reservoir = choix('evolution_reservoir_H', 'Réservoir H₂ liquide — niveau d’évolution', ['-','','+'], '', format_func=lambda n: niveaux[n])
        stockage = 'Réservoir H2 liquide'
        st.warning('Réservoir H₂ : une seule référence chiffrée est disponible. Les trois niveaux utilisent cette référence tant que leurs caractéristiques ne sont pas personnalisées.')
        afficher_composant(stockage, 'Réservoir H₂ liquide — caractéristiques spécifiques', suffix_widget='_'+({'-':'actuel','':'probable','+':'ambitieux'}[niveau_reservoir]))
        afficher_composant('Moteur électrique', 'Moteur électrique — caractéristiques spécifiques')
        choix_moteur = choix('moteurF','Type de moteur thermique',['Moteur thermique rapide','Moteur thermique semi-lent','Moteur thermique lent'])
        afficher_composant(choix_moteur, 'Moteur thermique — caractéristiques spécifiques')
        afficher_composant('Réservoir fioul', 'Réservoir fioul — caractéristiques spécifiques')
        scenario.update(choix_batterie=choix_bat,choix_pile=choix_pile,choix_moteur_thermique=choix_moteur,choix_stockage=stockage,evolution_reservoir_H=niveau_reservoir)
    # Coûts issus des colonnes explicites du CSV.
    sources_couts = {
        'cout_uni_batterie': (choix_bat, COL_PRIX_BAT_PILE),
        'cout_uni_pile': (choix_pile, COL_PRIX_BAT_PILE),
        'cout_uni_reservoir_H': (stockage, COL_PRIX_VOLUME),
        'cout_uni_reservoir_F': ('Réservoir fioul', COL_PRIX_VOLUME),
        'cout_uni_moteur_elec': ('Moteur électrique', COL_PRIX_MOTEUR),
        'cout_uni_moteur_F': (choix_moteur, COL_PRIX_MOTEUR),
        'cout_fixe_moteur_elec': ('Moteur électrique', COL_PRIX_FIXE_MOTEUR),
        'cout_fixe_moteur_F': (choix_moteur, COL_PRIX_FIXE_MOTEUR),
    }
    for k,(ligne,col) in sources_couts.items():
        scenario[k] = scenario['composants'][ligne].get(col)
        if scenario[k] is None: manquants.append(k+' ('+UNITES_COUTS[k]+')')
    for suffix in ('H', 'F'):
        cle = 'cout_uni_reservoir_'+suffix
        valeur = scenario[cle]
        scenario[cle+'_kwh'] = None if valeur is None else cout_reservoir_par_kwh(valeur, suffix)
    # Compatibilité avec les modules de calcul : aucun carburant pilote.
    scenario['part_mgo'] = 0.0
    scenario['rendement'] = nombre(next(iter(scenarios['rendement'].values())))
    st.divider()
    with st.container():
        st.header('3. Scénario ACV')
        with st.expander('Taille et mix électrique de référence', expanded=False):
            taille = choix('taille','Taille ACV (seuil indicatif : 5 000 GT de jauge, pas une masse)',['Gros bateau','Petit bateau'])
            mixes = list(NOMS_MIX_ACV)
            mix = choix('mix_v11','Mix électrique pour produire l’hydrogène (ACV)',mixes,mixes[1])
            scenario['taille'] = 1 if taille=='Gros bateau' else 2
            scenario['scenario_acv'] = mixes.index(mix)+1
            numero = scenario['scenario_acv']
            composition=BLOCS['scenarios_electricite']['scenario'+str(numero)]
            st.dataframe(pd.DataFrame([{'Filière (export OpenLCA)':k,'Quantité déclarée':v} for k,v in composition.items()]))
            scenario['coefficient_hydrogene'] = 1.0
            scenario['recharge_quai_provisoire'] = True
    st.divider()
    with st.container():
        st.header('4. Scénario énergie')
        with st.expander('Année de mise en service et actualisation', expanded=False):
            taux = champ('taux','Taux d’actualisation réel du LCC du navire (%)',3.2,True,True)
            scenario['taux_actualisation'] = None if taux is None else taux/100
            annee = champ('annee','Année de mise en service',2027,True,True)
            if annee is not None and (annee != int(annee) or annee < 2027): erreurs.append('Année de mise en service : entier ≥ 2027 (première année des prix électriques).')
            scenario['annee_mise_service'] = None if annee is None else int(annee)
        if scenario['methode_hybride']=='MATLAB':
            with st.expander('Installation électrique du navire — paramètres MATLAB', expanded=False):
                options=['Référence forte puissance','Configuration enregistrée page 4'] if ss.get('configuration_matlab') else ['Référence forte puissance']
                source=choix('dyn_source_v15_'+ident,'Origine des paramètres électriques',options)
                base=configuration_reference(navire.get('P_n')) if source==options[0] else copy.deepcopy(ss['configuration_matlab'])
                # Identifiants propres au navire et à la source ; une importation page 4 modifiée
                # initialise un nouveau jeu de champs, sans écraser un autre scénario.
                stamp=hashlib.sha256(repr(base).encode()).hexdigest()[:12]
                pre='mat15_'+ident+'_'+stamp+'_'
                pp={}
                st.caption('Référence maritime par similitude ; adapter les tensions, courants, couples et capacités au navire étudié.')
                for titre,refs_g,labels in GROUPES:
                    st.markdown('**'+titre+'**')
                    cols=st.columns(2)
                    for i,k in enumerate(refs_g):
                        with cols[i%2]:
                            # Les limites de courant peuvent être infinies si inconnues.
                            if k in ('I_pac_lim','I_bat_charge_lim','I_bat_decharge_lim'):
                                raw=widget(pre+k,st.text_input,labels[k]+' — '+k,str(base['parametres'][k]))
                                try: pp[k]=float(raw.replace(',','.'))
                                except ValueError: erreurs.append(k+' : nombre invalide.'); pp[k]=None
                            else:
                                pp[k]=champ(pre+k,labels[k]+' — '+k,base['parametres'][k],True)
                pp['tau_pac']=champ(pre+'tau','Constante de temps PAC (s)',base['parametres']['tau_pac'],True,True)
                kq=champ(pre+'kQ','Coefficient de charge k_Q (vide : C_n / Omega_n²)',base['parametres'].get('k_Q_charge'),False,True)
                if kq is not None: pp['k_Q_charge']=kq
                cfg=dict(parametres=pp,
                    nombre_chaines=champ(pre+'N','Nombre de chaînes identiques en parallèle',base['nombre_chaines'],True,True),
                    puissance_nominale_pac_W=champ(pre+'Pn','Puissance brute nominale PAC par chaîne (W)',base['puissance_nominale_pac_W'],True,True),
                    tolerance_energie_propulsive=champ(pre+'tol','Tolérance relative énergie et vitesse (fraction)',base['tolerance_energie_propulsive'],True,True),
                    mode=choix(pre+'mode','Modèle MATLAB',['long_trajet','transitoire'],base['mode']),
                    dossier_matlab=widget(pre+'dossier',st.text_input,'Dossier MATLAB (vide : dossier du projet)',base.get('dossier_matlab') or '').strip() or None,
                    pas_profil=champ(pre+'pas','Pas de profil (s ; vide : automatique)',base.get('pas_profil'),False,True),
                    pas_max_reduit=champ(pre+'pasmax','Pas maximal du modèle réduit (s)',base['pas_max_reduit'],True,True))
                eta=champ(pre+'etaquai','Rendement de la recharge à quai (%)',100*base.get('rendement_recharge_quai',1.),True,True)
                cfg['rendement_recharge_quai']=None if eta is None else eta/100
                try:
                    pp,N,Pn,tol=verifier_configuration(cfg)
                    cfg.update(parametres=pp,nombre_chaines=N,puissance_nominale_pac_W=Pn,tolerance_energie_propulsive=tol)
                    st.write('Puissance moteur installée : {:,.0f} kW | PAC brute installée : {:,.0f} kW | Batterie nominale : {:,.0f} kWh'.format(N*pp['C_n']*pp['Omega_n']/1000,N*Pn/1000,N*capacite_batterie_nominale_kwh(pp)))
                except (ValueError,TypeError,KeyError) as e: erreurs.append('Installation électrique : '+str(e))
                scenario['configuration_matlab']=cfg
        with st.expander('Production d’hydrogène : électrolyseur et facteurs de charge', expanded=False):
            numero = scenario['scenario_acv']
            trajectoire=choix('trajectoire_capex_v18','Trajectoire du CAPEX de l’électrolyseur',list(TRAJECTOIRES_CAPEX)+['Personnalisée'],'Neutre')
            scenario['trajectoire_capex']=trajectoire
            c0,c1=jalons_capex(trajectoire if trajectoire!='Personnalisée' else 'Neutre')
            scenario['capex_electrolyseur_kw']=champ('capex2027_'+trajectoire,'CAPEX 2027 (€/kW électrique installé)',c0,True,True)
            scenario['capex_electrolyseur_2050_kw']=champ('capex2050_'+trajectoire,'CAPEX 2050 (€/kW électrique installé)',c1,True,True)
            if all(scenario[k] is not None for k in ('capex_electrolyseur_kw','capex_electrolyseur_2050_kw')):
                st.line_chart(pd.DataFrame({'CAPEX (€/kW)':{a:capex_annuel(a,scenario['capex_electrolyseur_kw'],scenario['capex_electrolyseur_2050_kw']) for a in range(2027,2051)}}))
            scenario['vie_usine']=champ('vie_usine','Durée de vie de l’électrolyseur (années)',parametre_production('vie_usine'),True,True)
            financement=champ('financement_h2_v18','Coût réel du capital de production H₂ (%/an)',100*parametre_production('taux_financement_h2_reel'),True,True)
            scenario['taux_financement_h2']=None if financement is None else financement/100
            if scenario['vie_usine'] is not None and scenario['vie_usine']<=0: erreurs.append('Durée de vie de l’électrolyseur strictement positive.')
            maint=champ('maintenance_electrolyseur_pct','Maintenance annuelle (% du CAPEX)',100*parametre_production('maintenance_electrolyseur_fraction'),True,True)
            scenario['maintenance_electrolyseur_fraction']=None if maint is None else maint/100
            if maint is not None and maint>100: erreurs.append('Maintenance : entre 0 et 100 % du CAPEX/an.')
            st.write('Consommation : {:g} kWh/kg (électrolyse) + {:g} kWh/kg (liquéfaction).'.format(CONSO_ELECTROLYSE, CONSO_LIQUEFACTION))
            for filiere,nom,actif in [('photovoltaique','photovoltaïque',numero in (3,4)),('eolien','éolien',numero in (3,5))]:
                if not actif: continue
                for k,label in [('cf_'+filiere,'Facteur de charge '+nom+' (%)'),('part_surplus_'+filiere,'Part de la production '+nom+' accessible en surplus (%)')]:
                    x=champ(k+'_pct',label,round(100*parametre_production(k),8),True,True)
                    scenario[k]=None if x is None else x/100
                    if x is not None and not 0<x<=100: erreurs.append(label+' : ]0, 100].')
            try:
                if erreurs or manquants: cf=None
                else: cf=facteur_charge_production(numero, **{k:scenario.get(k) for k in ('cf_photovoltaique','cf_eolien','part_surplus_photovoltaique','part_surplus_eolien')})
            except ValueError as e:
                erreurs.append(str(e)); cf=None
            scenario['facteur_charge']=cf
            scenario['heures_electrolyse']=None if cf is None else 8760*cf
            if cf is not None: st.write('Facteur de charge résultant de l’électrolyseur : {:.2%} ({:.0f} h équivalentes/an, calculées).'.format(cf,8760*cf))
        for k,f,label in [('prix_elec_hydro','prix_elec_hydro.csv','Électricité pour H₂ (€/kWh)'),('prix_elec_quai','prix_elec_quai.csv','Électricité à quai (€/kWh)'),('prix_mgo','prix_mgo.csv','Fioul MGO (€/MWh)')]:
            with st.expander(label, expanded=False):
                numero = scenario['scenario_acv']
                if k=='prix_elec_hydro':
                    option=choix('prix_hydro_v10_mix'+str(numero),'Hypothèse de marché CRE',list(CHOIX_CRE)+['Personnalisé'],PRIX_CRE_DEFAUT[numero])
                    token=k+'_v18_'+str(numero)+'_'+option
                    if option!='Personnalisé':
                        coefficient=parametre_production('coefficient_surplus_prix')
                        decotes=jalons_decote()
                        prix_ok=True
                        if numero>=3:
                            coefficient=champ('coef_surplus_prix_v18','Coefficient de surplus appliqué au prix (0 à 1)',coefficient,True,True)
                            if coefficient is None or coefficient>1:
                                erreurs.append('Coefficient de surplus du prix : entre 0 et 1.')
                                prix_ok=False
                            decote=choix('decote_v18','Scénario de décote renouvelable',list(SCENARIOS_DECOTE),'Référence CRE')
                            decotes=jalons_decote(decote if decote!='Personnalisée' else 'Référence CRE')
                            scenario['scenario_decote']=decote
                            if decote=='Personnalisée':
                                for filiere,nom,actif in [('photovoltaique','PV',numero in (3,4)),('eolien','éolien',numero in (3,5))]:
                                    if not actif: continue
                                    d0,d1=decotes[filiere]
                                    valeurs=[champ('decote_'+filiere+'_'+str(a),'Décote '+nom+' '+str(a)+' (%)',100*d,True,True) for a,d in ((2025,d0),(2050,d1))]
                                    if any(x is None or x>100 for x in valeurs):
                                        erreurs.append('Décote : entre 0 et 100 %.')
                                        prix_ok=False
                                    else: decotes[filiere]=tuple(x/100 for x in valeurs)
                            scenario['coefficient_surplus_prix']=coefficient
                            scenario['decotes_prix']=decotes
                        scenario[k+'_choix']=option
                        if prix_ok:
                            try:
                                valeurs=prix_hydro_reference(numero,option,coefficient,decotes)
                                scenario[k]=valeurs
                                st.line_chart(pd.DataFrame({'Prix (€/kWh)':valeurs}))
                            except ValueError as e:
                                erreurs.append(str(e)); scenario[k]=None
                        else: scenario[k]=None
                        continue
                    default=texte_serie(prix_hydro_reference(numero,PRIX_CRE_DEFAUT[numero]))
                elif k=='prix_elec_quai':
                    options=['Contrat bas','Contrat central','Contrat haut','Personnalisé']
                    option=choix('prix_quai_v11_mix'+str(numero),'Contrat à prix fixe (euros constants)',options,'Contrat central')
                    ref_quai={'Contrat bas':'Optimiste','Contrat central':'Neutre','Contrat haut':'Pessimiste','Personnalisé':'Neutre'}
                    default=prix_reference(f,ref_quai[option])
                    token=k+'_v11_'+str(numero)+'_'+option
                else:
                    option=choix(k+'_choix','Scénario de prix — '+label,['Pessimiste','Neutre','Optimiste','Personnalisé'],'Neutre')
                    default=prix_reference(f,option if option!='Personnalisé' else 'Neutre',taille=='Gros bateau')
                    token=k+'_'+option+'_'+taille
                if option=='Personnalisé':
                    up=st.file_uploader('Importer '+label+' : CSV annee,prix',type=['csv'],key=prefix+token+'_upload')
                    if up is not None:
                        try:
                            contenu=up.getvalue().decode('utf-8-sig')
                            signature=hashlib.sha256(up.getvalue()).hexdigest()
                            if memo.get(token+'_sha')!=signature:
                                memo[token+'_sha']=signature
                                memo[token]=contenu
                                ss[prefix+token]=contenu
                        except UnicodeError: erreurs.append(label+' : CSV UTF-8 attendu.')
                texte=widget(token,st.text_area,'Années et prix — '+label+' (CSV annee,prix)',default,height=150)
                try:
                    valeurs=lire_prix(texte) if k=='prix_mgo' else lire_prix_electrique(texte)
                    if annee is not None and min(valeurs)>(min(annee,2050) if k=='prix_mgo' else annee): erreurs.append(label+' : prix manquant pour l’année de mise en service.')
                    if k=='prix_mgo' and annee is not None and max(valeurs)<min(2050,annee+max(0,math.ceil(navire['T_vie'] or 1)-1)):
                        erreurs.append(label+' : série trop courte avant 2050.')
                    scenario[k]=valeurs
                    st.line_chart(pd.DataFrame({'Prix':list(valeurs.values())},index=list(valeurs.keys())).sort_index())
                except ValueError as e:
                    erreurs.append(label+' : '+str(e)); scenario[k]=None
                scenario[k+'_choix']=option
    if erreurs: st.error('\n'.join(erreurs))
    if manquants: st.warning('Données manquantes : '+', '.join(manquants))
    # Un changement invalide la validation et les résultats antérieurs ; copies indépendantes.
    if ss.get('navire') != navire or ss.get('scenario') != scenario:
        ss['etude_validee']=False
        ss.pop('resultats',None); ss.pop('navir_H2',None)
    ss['navire']=copy.deepcopy(navire); ss['scenario']=copy.deepcopy(scenario)
    st.divider()
    with st.expander('Validation et calculs', expanded=True):
        if st.button('Valider les paramètres de l’étude',disabled=bool(erreurs or manquants)):
            ss['etude_validee']=True
        if ss.get('etude_validee'): st.success('Paramètres enregistrés pour cette session.')
        autorise = True
        if navire.get('diagnostics_profil',{}).get('interruptions',0):
            autorise = widget(ident+'accept_gaps_'+mode+'_'+hashlib.sha256(texte_profil.encode('utf-8')).hexdigest(), st.checkbox, 'Accepter l’interpolation de puissance sur les interruptions de mesure', False)
        if st.button('Tester le dimensionnement', disabled=not ss.get('etude_validee',False) or not autorise):
            ss.pop('navir_H2',None)
            ss.pop('resultats',None)
            try:
                with st.spinner('Calcul du dimensionnement...'):
                    ss['navir_H2'] = dimensionner_etude(navire,scenario)
            except Exception as e:
                st.error('Dimensionnement interrompu : '+type(e).__name__+' : '+str(e))
        if not autorise:
            ss.pop('resultats',None)
        if st.button('Calculer l’étude complète (ACV et économie)', disabled=not ss.get('etude_validee',False) or not autorise):
            ss.pop('resultats',None)
            ss.pop('navir_H2',None)
            try:
                with st.spinner('Dimensionnement, ACV et économie...'):
                    dim = dimensionner_etude(navire, scenario)
                    ss['navir_H2'] = dim
                    ss['resultats'] = calculer_etude(navire, scenario, dim)
                st.success('Calcul terminé. Ouvrir la page 3 — Résultats.')
            except Exception as e:
                st.error('Calcul interrompu : '+type(e).__name__+' : '+str(e))
    if 'navir_H2' in ss and autorise:
        dim = ss['navir_H2']
        for avertissement in dim.get('avertissements', []): st.warning(avertissement)
        if not dim['convergence']:
            st.warning('Boucle non convergée : résultats provisoires, ne pas utiliser pour l’ACV ou l’économie.')
        else:
            st.success('Boucle de masse convergée.')
        with st.expander('Résultats techniques du dimensionnement'):
            st.write({k:dim[k] for k in ('Kwpile_Paul','Kwhbatterie_Paul','Pmoy_H','Pmoy_F','Puissance moteur diesel [kW]','Puissance moteur hydrogène [kW]','kg_réservoir_H_Paul','kg_réservoir_F_Paul','V_tot_Paul','fenetre_lissage_s')})
        with st.expander('Dictionnaire complet navir_H2'):
            st.json(dim)
    with st.expander('Vérifier le dictionnaire navire'):
        st.json({k:v for k,v in navire.items() if k not in ('t','v')})
    with st.expander('Vérifier le dictionnaire scenario'):
        # JSON d’affichage : les limites inconnues ne sont pas des nombres JSON finis.
        def lisible(x):
            if isinstance(x,dict): return {k:lisible(v) for k,v in x.items()}
            if isinstance(x,float) and not math.isfinite(x): return str(x)
            return x
        st.json(lisible(scenario))
