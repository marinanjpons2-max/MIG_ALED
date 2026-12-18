"""Contrôles régression V18 sans dépendance Streamlit, MATLAB ni OpenLCA."""
import sys, math, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from parametres import *
from scenarios_energie import *
from LCC import CalculateurLCC, calculer_flux_etude
from abattage import actualiser_flux

for t,end in zip(TRAJECTOIRES_CAPEX,(360,270,180)):
    a,b=jalons_capex(t)
    assert a==450 and b==end
    assert capex_annuel(2027,a,b)==a and capex_annuel(2050,a,b)==b
    assert capex_annuel(2080,a,b)==b and b<capex_annuel(2040,a,b)<a
assert capex_scenario({'capex_electrolyseur_kw':123},2040)==123
assert capex_scenario({},2050)==270
for mix in range(1,6):
    vals=[prix_hydro_reference(mix,m) for m in CHOIX_CRE]
    assert all(vals[0][y]<=vals[1][y]<=vals[2][y] for y in vals[0])
    if mix<=2:
        assert vals[1][2050]==.075
        assert prix_hydro_reference(mix,'Central',0)==vals[1]
    else:
        assert prix_hydro_reference(mix,'Central',0)[2050]==.005
        assert prix_hydro_reference(mix,'Central',.55,jalons_decote('Forte (×1,5)'))[2050]<vals[1][2050]
        assert prix_hydro_reference(mix,'Central',.55,jalons_decote('Sans décote'))[2050]>vals[1][2050]
assert math.isclose(facteur_charge_production(3),1200/8760)
assert facteur_charge_production(3,cf_photovoltaique=.30)>facteur_charge_production(3)
assert facteur_charge_production(3,cf_eolien=.35)>facteur_charge_production(3)
assert math.isclose(CalculateurLCC({},None,[],taux_i=.05).calculer_crf(20),.0802425871906913)
refs=references_scenarios()
sel=['Batterie','Pile','Moteur électrique','Moteur thermique rapide','Réservoir H2 liquide','Réservoir fioul','coque de bateau']
sc=dict(choix_batterie='Batterie',choix_pile='Pile',choix_moteur_thermique='Moteur thermique rapide',
        composants={n:{k:nombre(v) for k,v in refs[n].items() if v} for n in sel},
        taux_actualisation=.032,annee_mise_service=2027,scenario_acv=3,part_mgo=0,
        vie_usine=20,taux_financement_h2=.05,capex_electrolyseur_kw=450,capex_electrolyseur_2050_kw=270,
        maintenance_electrolyseur_fraction=.05,prix_elec_hydro=prix_hydro_reference(3),
        prix_elec_quai=lire_prix(prix_reference('prix_elec_quai.csv','Neutre')),
        prix_mgo=lire_prix(prix_reference('prix_mgo.csv','Neutre',False)))
for k,ligne,col in [('cout_uni_reservoir_H','Réservoir H2 liquide',COL_PRIX_VOLUME),('cout_uni_reservoir_F','Réservoir fioul',COL_PRIX_VOLUME),('cout_uni_moteur_elec','Moteur électrique',COL_PRIX_MOTEUR),('cout_uni_moteur_F','Moteur thermique rapide',COL_PRIX_MOTEUR),('cout_fixe_moteur_elec','Moteur électrique',COL_PRIX_FIXE_MOTEUR),('cout_fixe_moteur_F','Moteur thermique rapide',COL_PRIX_FIXE_MOTEUR)]:
    sc[k]=sc['composants'][ligne][col]
nav=dict(T_vie=25.5,t_util=4000,v_tot=1000)
dim={'Kwpile_Paul':300,'Kwhbatterie_Paul':100,'Puissance moteur hydrogène [kW]':350,'Puissance moteur diesel [kW]':350,
     'kg_réservoir_H_Paul':100,'kg_réservoir_F_Paul':150,'Pmoy_H':400,'Pmoy_F':500,
     'Pmoy_mecanique_H':200,'Pmoy_mecanique_F':200,'bilan_pile_batterie':{'energie_quai_trajet_kwh':10},'duree_trajet_h':2}
a=calculer_flux_etude(nav,sc,dim,'H')
f=a['flux']; assert f[0]['capex_electrolyseur_kw']==450 and f[-1]['capex_electrolyseur_kw']==270
assert all(x['taux_financement_h2']==.05 for x in f)
assert f[-1]['fraction']==.5
b=calculer_flux_etude(nav,dict(sc,taux_actualisation=.10),dim,'H')
assert a['prix_h2']==b['prix_h2']
assert actualiser_flux(a,.032)['cout_total_actualise']>actualiser_flux(b,.10)['cout_total_actualise']
c=calculer_flux_etude(nav,dict(sc,taux_financement_h2=.08),dim,'H')
assert all(x<y for x,y in zip(a['prix_h2'],c['prix_h2']))
d=calculer_flux_etude(nav,dict(sc,cf_eolien=.35),dim,'H')
assert all(x>y for x,y in zip(a['prix_h2'],d['prix_h2']))
e=calculer_flux_etude(nav,dict(sc,prix_elec_hydro=prix_hydro_reference(3,coefficient_surplus=.4)),dim,'H')
assert all(x>y for x,y in zip(a['prix_h2'],e['prix_h2']))
assert a['opex_electricite_quai']==e['opex_electricite_quai']
print('V18 : trajectoires CAPEX et décotes, prix, CF, flux annuels, taux indépendants, quai et année fractionnaire OK.')
