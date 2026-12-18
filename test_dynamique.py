"""Tests du raccord Python uniquement. Aucun MATLAB/Simulink réel nécessaire.
Les réponses factices sont exclusivement utilisées par les tests, jamais par l'application.
"""
import sys, copy, math, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from scipy.integrate import trapezoid
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from dynamique_pac import simulation, stan, main, raccord
from dynamique_pac.parametres import parametres
from parametres import *
from liens import dimensionner_etude, calculer_etude
assert 'matlab.engine' not in sys.modules

# Vérifications des entrées.
p=copy.deepcopy(parametres)
assert math.isclose(raccord.capacite_batterie_nominale_kwh(p),4.8)
t,P=raccord.lire_profil_puissance('t,P\n0,0\n5,0.2\n10,0.88','kW')
assert P.tolist()==[0,200,880]
t2,P2=raccord.lire_profil_puissance('temps_s;puissance_kW\n0;0,2\n10;0,88','kW')
assert P2.tolist()==[200,880]
for texte in ['t,P\n1,0\n2,1','t,P\n0,2\n0,1','t,P\n0,2\n1,-1','t,P\n0,2\n1,nan']:
    try: raccord.lire_profil_puissance(texte)
    except ValueError: pass
    else: raise AssertionError('Profil invalide accepté')
with tempfile.TemporaryDirectory() as d:
    try: simulation.verifier_fichiers('long_trajet',d)
    except FileNotFoundError as e: assert 'PAC_DC_reduit.slx' in str(e) and 'untitled2.m' in str(e)
    else: raise AssertionError('Fichiers absents acceptés')

# Simulation factice pour tester le contrat de données, sans remplacer le calcul réel.
def sim_factice(t,P,p,mode='long_trajet',**kw):
    t=np.asarray(t,dtype=float); P=np.asarray(P,dtype=float)
    eprop=float(trapezoid(P,t)); ep=1.1*P; eb=np.zeros_like(P)
    ep_j=float(trapezoid(ep,t)); s0=p['SoC_0']; sf=s0
    r=dict(E_prop=eprop,E_prop_consigne=eprop,E_pac=ep_j,E_bat_decharge=0.,E_bat_charge=0.,E_bat_net=0.,E_totale=ep_j,
           P_pac=ep,t_P_pac=t,P_bat=eb,t_P_bat=t,P_pac_max=float(max(ep)),P_bat_decharge_max=0.,P_bat_charge_max=0.,I_pac_max=1.,I_bat_max=0.,SoC_initial=s0,SoC_final=sf,SoC_min=sf,SoC_max=s0,Delta_SoC=0.,Amplitude_SoC=0.,SoC_valide=True,erreur_max=0.,erreur_moyenne=0.,erreur_RMS=0.,erreur_relative=0.,temps_simulink=.01,temps_calcul=.02,mode=mode)
    return r
cfg=dict(parametres=p,nombre_chaines=2,puissance_nominale_pac_W=1000.,tolerance_energie_propulsive=.05,mode='long_trajet',pas_profil=None,pas_max_reduit=1.,dossier_matlab=None)
with patch.object(simulation,'simuler',side_effect=sim_factice) as mock:
    resume=stan.calculer(t,P,p)
    assert resume==[80.,100.,0.]
    resume2,r=stan.calculer(t,P,p,details=True)
    assert resume==resume2 and 'E_pac' in r
    dim=raccord.bilan_navire(t,2*P,cfg)
    assert dim['nombre_moteurs']==2 and dim['puissance_pile_nom_W']==2000
    assert dim['batterie_wh']==9600 and dim['bilan_pile_batterie']['part_pile_nette']==1
    assert math.isclose(dim['energie_pile_j'],2*r['E_pac'])
    assert math.isclose(dim['energie_propulsive_j'],2*r['E_prop'])
    assert dim['masse_h']>0
    assert mock.call_count==3
with patch.object(main,'simuler',side_effect=sim_factice) as mock:
    etude=main.lancer_etude(t,P,p,[1,5,10],mode='transitoire')
    assert list(etude)==[1.,5.,10.] and mock.call_count==3
    assert [c.args[2]['tau_pac'] for c in mock.call_args_list]==[1.,5.,10.]
    assert all(c.kwargs['mode']=='transitoire' for c in mock.call_args_list)
    tabs=main.tableaux(etude); assert len(tabs)==4 and all(len(tab.columns)==3 for tab in tabs.values())
    assert math.isclose(tabs['BILANS ENERGETIQUES'].loc['Energie PAC (Wh)','1 s'],etude[1.]['E_pac']/3600)
# Un trajet invalide ne doit pas être repris par le modèle historique.
def mauvais(*args,**kw):
    r=sim_factice(*args,**kw); r['SoC_valide']=False; return r
with patch.object(simulation,'simuler',side_effect=mauvais):
    try: raccord.bilan_navire(t,2*P,cfg)
    except ValueError as e: assert 'charge' in str(e)
    else: raise AssertionError('SoC hors limites accepté')
# Vérification du chemin complet de l’étude avec une réponse MATLAB factice.
refs=references_navires(); sc=references_scenarios(); n=refs['ferry_navette']
keys=['L','B','T_A','T_F','volume','lcb','C_M','C_WP','A_BT','h_B','A_T','C_stern','S','i_E']
sel=['Batterie','Pile','Moteur électrique','Moteur thermique rapide','Réservoir H2 liquide','Réservoir fioul','coque de bateau']
scenario=dict(choix_batterie='Batterie',choix_pile='Pile',choix_moteur_thermique='Moteur thermique rapide',composants={name:{k:nombre(v) for k,v in sc[name].items() if v} for name in sel}, taux_actualisation=.032,annee_mise_service=2027,taille=2,scenario_acv=2,coefficient_hydrogene=1.,soc_final=1.)
for k in ('vie_usine','rendement','part_mgo'): scenario[k]=nombre(next(iter(sc[k].values())))
for k,f in [('prix_elec_hydro','prix_elec_hydro.csv'),('prix_elec_quai','prix_elec_quai.csv'),('prix_mgo','prix_mgo.csv')]:scenario[k]=lire_prix(prix_reference(f,'Neutre',True))
for k,ligne,col in [('cout_uni_reservoir_H','Réservoir H2 liquide',COL_PRIX_VOLUME),('cout_uni_reservoir_F','Réservoir fioul',COL_PRIX_VOLUME),('cout_uni_moteur_elec','Moteur électrique',COL_PRIX_MOTEUR),('cout_uni_moteur_F','Moteur thermique rapide',COL_PRIX_MOTEUR),('cout_fixe_moteur_elec','Moteur électrique',COL_PRIX_FIXE_MOTEUR),('cout_fixe_moteur_F','Moteur thermique rapide',COL_PRIX_FIXE_MOTEUR)]:scenario[k]=scenario['composants'][ligne][col]
t,v=lire_profil(profil_reference('ferry_navette').read_text(encoding='utf-8-sig'),{},True)
nav=dict(n,geo={k:n[k] for k in keys},prop={'P_n':n['P_n']},t=t,v=v,marge_secu=.25,marge_batterie=.1,fenetre_lissage_s=60)
nav['v_tot']=volume_total(*(nav[k] for k in ('L','B','volume','h_tot','T_A','T_F')))
# Deux chaînes fictives de taille navire uniquement pour le contrôle du raccord.
p_nav=dict(p,C_n=10000.,C_max=30000.,Q_Ah=1000.)
cfg_nav=dict(cfg,parametres=p_nav,puissance_nominale_pac_W=2e6)
scenario.update(methode_hybride='MATLAB',configuration_matlab=cfg_nav)
with patch.object(simulation,'simuler',side_effect=sim_factice) as mock:
    d=dimensionner_etude(nav,scenario)
    assert d['convergence'] and d['source_bilan']=='MATLAB / Stan'
    assert d['Kwpile_Paul']==4000 and d['Kwhbatterie_Paul']==96
    assert d['nombre_moteurs_H']==2 and d['Puissance moteur hydrogène [kW]']==2000
    r=calculer_etude(nav,scenario,d)
    b=d['bilan_pile_batterie']
    assert math.isclose(r['COEFFICIENTSH']['hydrogene'],b['masse_H2_kg']*nav['T_vie']*nav['t_util']/d['duree_trajet_h'])
    assert math.isclose(r['resultats_LCC']['H']['energie_quai_annuelle'],0.)
    comp=next(c for c in r['resultats_LCC']['H']['composants'] if c['nom']=='Moteur électrique')
    assert comp['cout_fixe']==2*scenario['cout_fixe_moteur_elec']
    assert comp['nombre_moteurs']==2
    Path(r['acv']['rapport']).unlink()
    print('Raccord MATLAB factice → dimensionnement convergé → ACV/LCC : OK, appels', mock.call_count)
with patch.object(simulation,'simuler',side_effect=RuntimeError('MATLAB absent')):
    try: dimensionner_etude(nav,scenario)
    except RuntimeError as e: assert str(e)=='MATLAB absent'
    else: raise AssertionError('Substitution historique silencieuse')
print('Tests de la V14 : profils, Stan, main multi-tau, contrôles et flux ACV/LCC OK. Aucun Simulink réel exécuté.')

# V15 : référence forte puissance et facture à quai non nulle.
from dynamique_pac.parametres_maritimes import configuration_reference
from LCC import calculer_flux_etude
from parametres import prix_annuel
ref_cfg=configuration_reference(2e6)
p_ref,N_ref,P_ref,tol_ref=raccord.verifier_configuration(ref_cfg)
assert N_ref==3 and P_ref==1e6
assert math.isclose(p_ref['C_n']*p_ref['Omega_n'],880000)
assert math.isclose(raccord.capacite_batterie_nominale_kwh(p_ref),960)
assert math.isclose((p_ref['E_0']-p_ref['R_d']*p_ref['I_pac_lim'])*p_ref['I_pac_lim'],1e6)
assert configuration_reference()['parametres'] is not ref_cfg['parametres']
# Vérification du tarif portuaire sur un déficit SoC effectif, avec pertes en navigation.
def sim_decharge(t,P,p,mode='long_trajet',**kw):
    r=sim_factice(t,P,p,mode,**kw)
    t=np.asarray(t); P=np.asarray(P)
    s0=p['SoC_0']; sf=s0-.01
    chim=p['Q_Ah']*(p['kappa_1']*(s0-sf)+p['kappa_2']*(s0*s0-sf*sf)/2)*3600
    eb=.9*chim  # 10% de pertes internes, réponse de test uniquement
    Pb=P*eb/r['E_prop']; Ppac=1.1*P-Pb
    r.update(E_pac=float(trapezoid(Ppac,t)),P_pac=Ppac,P_pac_max=float(max(Ppac)),
        E_bat_decharge=eb,E_bat_net=eb,P_bat=Pb,P_bat_decharge_max=float(max(Pb)),
        SoC_final=sf,SoC_min=sf,Delta_SoC=sf-s0,Amplitude_SoC=s0-sf)
    r['E_totale']=r['E_pac']+eb
    return r
scenario['configuration_matlab']=dict(cfg_nav,rendement_recharge_quai=.9)
with patch.object(simulation,'simuler',side_effect=sim_decharge):
    d15=dimensionner_etude(nav,scenario)
    b15=d15['bilan_pile_batterie']
    expected=2*p_nav['Q_Ah']*(p_nav['kappa_1']*.01+p_nav['kappa_2']*(.8**2-.79**2)/2)/1000
    assert math.isclose(b15['energie_batterie_a_restituer_kwh'],expected)
    assert math.isclose(b15['energie_quai_trajet_kwh'],expected/.9)
    assert math.isclose(b15['pertes_recharge_quai_kwh'],expected/.9-expected)
    r15=calculer_etude(nav,scenario,d15)
    l15=r15['resultats_LCC']['H']; q=expected/.9*nav['t_util']/d15['duree_trajet_h']
    assert math.isclose(l15['energie_quai_annuelle'],q)
    for f in l15['flux']:
        assert math.isclose(f['energie_quai_kwh'],q*f['fraction'])
        assert math.isclose(f['opex_electricite_quai'],f['energie_quai_kwh']*prix_annuel(scenario['prix_elec_quai'],f['annee'],None))
    sc15=copy.deepcopy(scenario); sc15['prix_elec_quai']={k:2*v for k,v in scenario['prix_elec_quai'].items()}
    ll=calculer_flux_etude(nav,sc15,d15,'H')
    assert np.allclose(ll['opex_electricite_quai'],2*np.array(l15['opex_electricite_quai']))
    assert np.allclose(ll['opex_hydrogene'],l15['opex_hydrogene'])
    assert r15['resultats_LCC']['F']['energie_quai_annuelle']==0
    Path(r15['acv']['rapport']).unlink()
print('V15 : référence maritime, déficit SoC non nul, pertes chargeur et prix portuaire indépendant du prix H2 : OK.')
