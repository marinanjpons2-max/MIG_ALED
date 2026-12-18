"""Tests V11 : tarifs, facteur de charge et raccordement complet des quinze variantes."""
import sys, copy, math, csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from parametres import *
from liens import dimensionner_etude, calculer_etude
from LCC import CalculateurLCC
from interface import BLOCS
for m in range(1,6):
    p=[lire_prix(prix_reference('prix_elec_hydro.csv',c,mix=m)) for c in CHOIX_CRE]
    assert all(list(q)==list(range(2027,2051)) for q in p)
    assert all(p[0][y]<=p[1][y]<=p[2][y] for y in p[0])
    if m<=2: assert [p[i][2050] for i in range(3)]==[.055,.075,.1]
    if m<=2: assert HEURES_ELECTROLYSE[m] == 7500
for c,expected in [('Optimiste',.12),('Neutre',.155),('Pessimiste',.2)]:
    assert set(lire_prix(prix_reference('prix_elec_quai.csv',c)).values())=={expected}
assert BLOCS['scenarios_electricite']['scenario3']['Electricity, hydropower, at run-of-river power plant']==0
assert BLOCS['scenarios_electricite']['scenario3']['Electricity, production mix photovoltaic, at plant']==.5
# Same energy consumption per kg, fixed costs inverse to hours, no double counting.
models=[]
for h in (1000,2000,7500):
    mod=CalculateurLCC({},None,[],taux_i=.032,prix_elec_kwh=.05,facteur_charge=h/8760)
    mod.lhv_kwh_kg=33.3
    prix=mod.calculer_prix_h2_par_kwh(); x=mod.detail_prix_h2
    assert math.isclose(prix*33.3,x['prix_h2_eur_kg'])
    assert math.isclose(x['prix_h2_eur_kg'],sum(x[k] for k in ('cout_elec_electrolyse_eur_kg','cout_fixe_electrolyse_eur_kg','cout_elec_liquefaction_eur_kg','cout_fixe_liquefaction_eur_kg')))
    models.append(x)
assert math.isclose(models[0]['cout_fixe_electrolyse_eur_kg'],2*models[1]['cout_fixe_electrolyse_eur_kg'])
assert models[0]['cout_elec_electrolyse_eur_kg']==models[1]['cout_elec_electrolyse_eur_kg']
for cf in (0,-1,1.1,float('nan')):
    try: CalculateurLCC({},None,[],facteur_charge=cf)
    except ValueError: pass
    else: raise AssertionError('facteur de charge invalide accepté')
# Full study on one small vessel, with each price/mix combination.
refs=references_navires(); sc=references_scenarios(); n=refs['ferry_navette']
keys=['L','B','T_A','T_F','volume','lcb','C_M','C_WP','A_BT','h_B','A_T','C_stern','S','i_E']
sel=['Batterie','Pile','Moteur électrique','Moteur thermique rapide','Réservoir H2 liquide','Réservoir fioul','coque de bateau']
scenario=dict(choix_batterie='Batterie',choix_pile='Pile',choix_moteur_thermique='Moteur thermique rapide',composants={name:{k:nombre(v) for k,v in sc[name].items() if v} for name in sel}, taux_actualisation=.032,annee_mise_service=2027,taille=2,coefficient_hydrogene=1.,soc_final=1.)
for k in ('vie_usine','rendement','part_mgo'): scenario[k]=nombre(next(iter(sc[k].values())))
for k,f in [('prix_elec_quai','prix_elec_quai.csv'),('prix_mgo','prix_mgo.csv')]:scenario[k]=lire_prix(prix_reference(f,'Neutre',False))
for k,ligne,col in [('cout_uni_reservoir_H','Réservoir H2 liquide',COL_PRIX_VOLUME),('cout_uni_reservoir_F','Réservoir fioul',COL_PRIX_VOLUME),('cout_uni_moteur_elec','Moteur électrique',COL_PRIX_MOTEUR),('cout_uni_moteur_F','Moteur thermique rapide',COL_PRIX_MOTEUR),('cout_fixe_moteur_elec','Moteur électrique',COL_PRIX_FIXE_MOTEUR),('cout_fixe_moteur_F','Moteur thermique rapide',COL_PRIX_FIXE_MOTEUR)]:scenario[k]=scenario['composants'][ligne][col]
t,v=lire_profil(profil_reference('ferry_navette').read_text(encoding='utf-8-sig'),{},True)
nav=dict(n,geo={k:n[k] for k in keys},prop={'P_n':n['P_n']},t=t,v=v,marge_secu=.25,marge_batterie=.1,fenetre_lissage_s=60)
nav['v_tot']=volume_total(*(nav[k] for k in ('L','B','volume','h_tot','T_A','T_F')))
dim=dimensionner_etude(nav,scenario)
for mix in range(1,6):
    costs=[]; acvs=[]
    for variant in CHOIX_CRE:
        h=8760*facteur_charge_production(mix); scenario.update(scenario_acv=mix,heures_electrolyse=h,facteur_charge=h/8760,prix_elec_hydro=lire_prix(prix_reference('prix_elec_hydro.csv',variant,mix=mix)))
        before=copy.deepcopy(scenario); res=calculer_etude(nav,scenario,dim); assert before==scenario
        f=res['resultats_LCC']['H']['flux']; assert all(math.isclose(x['facteur_charge'],h/8760) for x in f)
        assert all(math.isclose(x['prix_h2']*33.3,x['prix_h2_eur_kg']) for x in f)
        costs.append(res['couts_hydrogene']); acvs.append(res['acv']['impacts_H']['Climate change']['valeur'])
        Path(res['acv']['rapport']).unlink()
    assert costs[0]<costs[1]<costs[2]; assert acvs[0]==acvs[1]==acvs[2]
    print('Mix',mix,'OK, coûts bas/central/haut',*[round(x) for x in costs])
# User-editable renewables utilisation actually reaches LCC.
scenario.update(scenario_acv=4,cf_photovoltaique=.30,heures_electrolyse=2000,facteur_charge=facteur_charge_production(4,cf_photovoltaique=.30),prix_elec_hydro=lire_prix(prix_reference('prix_elec_hydro.csv','Central',mix=4)))
a=calculer_etude(nav,scenario,dim); Path(a['acv']['rapport']).unlink()
scenario.update(cf_photovoltaique=.15,heures_electrolyse=1000,facteur_charge=facteur_charge_production(4,cf_photovoltaique=.15))
b=calculer_etude(nav,scenario,dim); Path(b['acv']['rapport']).unlink()
assert a['couts_hydrogene'] < b['couts_hydrogene']
assert a['acv']['impacts_H']==b['acv']['impacts_H']
print('15 variantes + modification du facteur de charge : OK')

# Test formule de production, indépendance de la durée du liquéfacteur et prix personnalisés.
assert math.isclose(facteur_charge_production(3),1200/8760)
assert math.isclose(facteur_charge_production(4),1000/8760)
assert math.isclose(facteur_charge_production(5),1500/8760)
def detail(**kw):
    m=CalculateurLCC({},None,[],taux_i=.032,prix_elec_kwh=.1,**kw)
    m.calculer_prix_h2_par_kwh(); return m.detail_prix_h2
base=detail()
assert math.isclose(base['cout_elec_electrolyse_eur_kg'],5.6)
assert math.isclose(base['cout_elec_liquefaction_eur_kg'],1.)
assert math.isclose(detail(capex_electrolyseur_kw=900)['cout_fixe_electrolyse_eur_kg'],2*base['cout_fixe_electrolyse_eur_kg'])
assert detail(duree_vie_usine=10)['cout_fixe_electrolyse_eur_kg']>base['cout_fixe_electrolyse_eur_kg']
assert detail(duree_vie_usine=10)['cout_fixe_liquefaction_eur_kg']==base['cout_fixe_liquefaction_eur_kg']
assert detail(maintenance_electrolyseur_fraction=.1)['cout_fixe_electrolyse_eur_kg']>base['cout_fixe_electrolyse_eur_kg']
# Passage effectif des variables de session dans les coûts et séries après 2050.
scenario.update(capex_electrolyseur_kw=900,maintenance_electrolyseur_fraction=.1,vie_usine=10,prix_elec_hydro=lire_prix_electrique('annee,prix\n2027,0.04\n2051,0.16\n2056,0.2'),prix_elec_quai=lire_prix_electrique('annee,prix\n2027,0.1\n2051,0.3'))
c=calculer_etude(nav,scenario,dim); Path(c['acv']['rapport']).unlink()
flux={x['annee']:x for x in c['resultats_LCC']['H']['flux']}
assert math.isclose(flux[2039]['prix_electricite_hydro_eur_kwh'],.1)
assert math.isclose(flux[2051]['prix_electricite_hydro_eur_kwh'],.16)
assert math.isclose(flux[2051]['prix_electricite_quai_eur_kwh'],.3)
assert flux[2052]['prix_electricite_quai_eur_kwh']==.3
assert flux[2027]['capex_electrolyseur_kw']==900 and flux[2027]['vie_electrolyseur_ans']==10 and flux[2027]['maintenance_electrolyseur_fraction']==.1
assert math.isclose(flux[2027]['cout_elec_electrolyse_eur_kg'],56*.04)
assert math.isclose(flux[2027]['cout_elec_liquefaction_eur_kg'],10*.04)
assert c['acv']['impacts_H']==b['acv']['impacts_H']
assert prix_annuel({2027:.1},2060)==.1
for texte in ('annee,prix\n2027,-1','annee,prix\n2027,0.1\n2027,0.2','annee,prix\n2027,nan'):
    try: lire_prix_electrique(texte)
    except ValueError: pass
    else: raise AssertionError('Prix invalide accepté')
print('Variables de production, prix personnalisés, extrapolation et ACV inchangée : OK')
for m in range(1,6):
    p=lire_prix(prix_reference('prix_elec_hydro.csv',PRIX_CRE_DEFAUT[m],mix=m))[2050]
    mod=CalculateurLCC({},None,[],taux_i=.032,prix_elec_kwh=p,facteur_charge=facteur_charge_production(m)); mod.calculer_prix_h2_par_kwh()
    print(m,p,facteur_charge_production(m),mod.detail_prix_h2['prix_h2_eur_kg'])
