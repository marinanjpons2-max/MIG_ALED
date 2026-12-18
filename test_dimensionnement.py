import sys, copy, time, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from parametres import *
from liens import dimensionner_etude
from resistance_geo import Boatgeo
refs=references_navires(); sc=references_scenarios()
keys=['L','B','T_A','T_F','volume','lcb','C_M','C_WP','A_BT','h_B','A_T','C_stern','S','i_E']
assert len(refs)==9
assert all(all(n.get(k) is not None for k in keys+['P_n','T_vie','t_util','m_vol','h_tot']) for n in refs.values())
sel=['Batterie','Pile','Moteur électrique','Moteur thermique rapide','Réservoir H2 liquide','Réservoir fioul']; scenario=dict(choix_batterie='Batterie',choix_pile='Pile',choix_moteur_thermique='Moteur thermique rapide',composants={n:{k:nombre(v) for k,v in sc[n].items() if v} for n in sel})
for nom, n in refs.items():
 p=profil_reference(nom); geo={k:n[k] for k in keys}; b=Boatgeo(**geo); vt=volume_total(*(n[k] for k in ('L','B','volume','h_tot','T_A','T_F')))
 print(nom,'C_B',round(b.C_B,3),'C_P',round(b.C_P,3),'v_tot',round(vt,2),'csv',n['v_tot'], flush=True)
 if p is None: continue
 d={}; t,v=lire_profil(p.read_text(encoding='utf-8-sig'),d,True)
 nav=dict(geo=geo,prop={'P_n':n['P_n']},t=t,v=v,marge_secu=.25,marge_batterie=.1,fenetre_lissage_s=60,h_tot=n['h_tot'])
 before=copy.deepcopy(nav); start=time.monotonic()
 try:
  x=dimensionner_etude(nav,scenario); assert before==nav
  assert x['convergence']
  assert not any('Holtrop' in w for w in x['avertissements'])
  b=x['comparaison_propulsive']
  assert math.isclose(b['facteur_masse'], b['masse_H_kg']/b['masse_F_kg'])
  assert math.isclose(b['facteur_volume'], b['volume_H_m3']/b['volume_F_m3'])
  assert any('Masse de l’appareil' in w for w in x['avertissements']) == (b['facteur_masse'] >= 2.)
  assert any('Volume minimal de l’appareil' in w for w in x['avertissements']) == (b['facteur_volume'] >= 3.)
  assert math.isclose(x['Pmoy_F']*x['duree_trajet_h']/12, x['masse_fioul_consommee_kg'])
  assert math.isclose(x['Pmoy_H']*x['duree_trajet_h']/33.3, x["Masse d'hydrogène consommée (kg)"])
  assert math.isclose(x['kg_réservoir_F_Paul'],x['masse_fioul_consommee_kg']*1.25)
  assert math.isclose(x['kg_réservoir_H_Paul'],x["Masse d'hydrogène consommée (kg)"]*1.25)
  print('  OK',x['convergence'],'n',len(x['historique_delta_m_kg']),'pile',round(x['Kwpile_Paul'],1),'bat',round(x['Kwhbatterie_Paul'],1),'T',round(x['geo_H']['T_A'],3),'seconds',round(time.monotonic()-start,2),flush=True)
 except Exception as e: raise RuntimeError('Échec pour '+nom) from e
