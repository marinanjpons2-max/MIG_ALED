"""Tests sans Streamlit, toutes références avec profil, scénario neutre."""
import sys, copy, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from parametres import *
from liens import dimensionner_etude, calculer_etude
from LCC import cout_reservoir_par_kwh
from faisabilite_volumique import comparaison_volumes
from maintenance import cout_annuel_maintenance, cout_intervention
from ratio_pile_batterie import ratio_pile_batterie
assert cout_annuel_maintenance(500,5)==100
assert cout_annuel_maintenance(0,0)==0
assert cout_intervention("Moteur électrique",1000,2)==2000
assert cout_intervention("coque de bateau",1000,2,100)==0
# 1 h, demande 10 kW, pile 8 kW, batterie 4 kWh.
b=ratio_pile_batterie([0,3600],[10000,10000],[8000,8000],8,4)
assert math.isclose(b["soc_final"],.5) and math.isclose(b["energie_quai_trajet_kwh"],2)
# Batterie pleine, excédent pile écrêté.
b=ratio_pile_batterie([0,3600],[5000,5000],[8000,8000],8,4)
assert math.isclose(b["energie_pile_ecretee_kwh"],3) and b["energie_quai_trajet_kwh"]==0
refs=references_navires(); sc=references_scenarios()
keys=['L','B','T_A','T_F','volume','lcb','C_M','C_WP','A_BT','h_B','A_T','C_stern','S','i_E']
sel=['Batterie','Pile','Moteur électrique','Moteur thermique rapide','Réservoir H2 liquide','Réservoir fioul','coque de bateau']
scenario=dict(choix_batterie='Batterie',choix_pile='Pile',choix_moteur_thermique='Moteur thermique rapide',composants={n:{k:nombre(v) for k,v in sc[n].items() if v} for n in sel}, taux_actualisation=.032,annee_mise_service=2027,taille=1,scenario_acv=2,coefficient_hydrogene=1.,soc_final=1.)
for k in ('vie_usine','rendement','part_mgo'): scenario[k]=nombre(next(iter(sc[k].values())))
scenario.update(heures_electrolyse=7500, facteur_charge=7500/8760)
for k,f in [('prix_elec_hydro','prix_elec_hydro.csv'),('prix_elec_quai','prix_elec_quai.csv'),('prix_mgo','prix_mgo.csv')]:scenario[k]=lire_prix(prix_reference(f,'Neutre',True))
for k,ligne,col in [('cout_uni_reservoir_H','Réservoir H2 liquide',COL_PRIX_VOLUME),('cout_uni_reservoir_F','Réservoir fioul',COL_PRIX_VOLUME),('cout_uni_moteur_elec','Moteur électrique',COL_PRIX_MOTEUR),('cout_uni_moteur_F','Moteur thermique rapide',COL_PRIX_MOTEUR),('cout_fixe_moteur_elec','Moteur électrique',COL_PRIX_FIXE_MOTEUR),('cout_fixe_moteur_F','Moteur thermique rapide',COL_PRIX_FIXE_MOTEUR)]:scenario[k]=scenario['composants'][ligne][col]
for nom,n in refs.items():
 p=profil_reference(nom)
 if p is None: continue
 t,v=lire_profil(p.read_text(encoding='utf-8-sig'),{},True)
 nav=dict(n,geo={k:n[k] for k in keys},prop={'P_n':n['P_n']},t=t,v=v,marge_secu=.25,marge_batterie=.1,fenetre_lissage_s=60)
 nav['v_tot']=volume_total(*(nav[k] for k in ('L','B','volume','h_tot','T_A','T_F')))
 avant=copy.deepcopy((nav,scenario)); dim=dimensionner_etude(nav,scenario); r=calculer_etude(nav,scenario,dim)
 assert (nav,scenario)==avant
 b=dim['bilan_pile_batterie']; assert 0<=b['soc_final']<=1
 assert math.isclose(b['energie_bus_kwh'],b['energie_pile_kwh']+b['energie_quai_trajet_kwh'],rel_tol=1e-7)
 assert math.isclose(r['resultats_LCC']['H']['energie_quai_annuelle'], b['energie_quai_trajet_kwh']*nav['t_util']/dim['duree_trajet_h'])
 assert math.isclose(r['COEFFICIENTSH']['hydrogene'],b['masse_H2_kg']*nav['T_vie']*nav['t_util']/dim['duree_trajet_h'])
 assert math.isclose(r['COEFFICIENTSF']['fioul'],dim['Pmoy_F']*nav['T_vie']*nav['t_util']*3.6)
 for type_prop in ('H','F'):
  assert next(c for c in r['resultats_LCC'][type_prop]['composants'] if c['nom']=='coque de bateau')['maintenance_annuelle']==0
 assert len(comparaison_volumes(nav,scenario,dim))==10
 print('Bilan quai',nom,'SOC',round(b['soc_final'],4),'kWh quai',round(b['energie_quai_trajet_kwh'],3), 'part',round(b['part_quai_nette'],6),flush=True)
 for x in ('H','F'):
  lcc=r['resultats_LCC'][x]; act=r['actualisation_'+x]
  assert math.isclose(act['cout_total_actualise'],lcc['capex_actualise']+act['opex_actualise'])
  assert len(lcc['flux'])==math.ceil(nav['T_vie'])
 assert math.isclose(r['acv']['tonne_co2_evitee'],(r['acv']['impacts_F']['Climate change']['valeur']-r['acv']['impacts_H']['Climate change']['valeur'])/1000)
 path=Path(r['acv']['rapport']); assert path.exists(); path.unlink()
 print(nom, 'OK',round(r['couts_fioul']),round(r['couts_hydrogene']),round(r['acv']['tonne_co2_evitee']),r['cout_abattement'],flush=True)
