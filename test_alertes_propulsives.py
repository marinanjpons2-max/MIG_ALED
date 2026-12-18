"""Non-régression des indicateurs de comparaison propulsive V18.1."""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent/'code python'))
from faisabilite_volumique import comparaison_propulsive, comparaison_volumes, alertes_propulsives
from unittest.mock import patch
from liens import dimensionner_etude

scenario = {
    'choix_moteur_thermique': 'Moteur thermique rapide', 'choix_pile': 'Pile',
    'choix_batterie': 'Batterie', 'composants': {
        'Moteur thermique rapide': {'Poids': 5., 'Volume': .003, 'Rendement(en %)':40.},
        'Moteur électrique': {'Poids':5., 'Volume': .0002},
        'Pile': {'Poids':1.6, 'Volume':.015},
        'Batterie': {'Poids':3.3, 'Volume':.002},
        'Réservoir H2 liquide': {'Poids':8.7}, 'Réservoir fioul': {'Poids':.1},
    }
}
dim = {'kg_réservoir_F_Paul':900., 'kg_réservoir_H_Paul':70.8,
       'masse_stockage_F_kg':90., 'masse_stockage_H_kg':70.8*8.7,
       'Puissance moteur diesel [kW]':100., 'Puissance moteur hydrogène [kW]':120.,
       'Kwpile_Paul':110., 'Kwhbatterie_Paul':100.,
       'geo_H':{'T_A':2.,'T_F':2.,'volume':101.}, 'V_tot_Paul':211.,
       'avertissements':['Alerte existante'], 'convergence':True}
b = comparaison_propulsive(scenario, dim)
assert b['masse_F_kg'] == 900+90+500
assert math.isclose(b['masse_H_kg'],70.8*(1+8.7)+600+110*1.6+100*3.3)
assert math.isclose(b['volume_F_m3'],1+.003*100)
assert math.isclose(b['volume_H_m3'],1+.0002*120+.015*110+.002*100)
assert math.isclose(b['facteur_masse'],b['masse_H_kg']/b['masse_F_kg'])
assert math.isclose(b['facteur_volume'],b['volume_H_m3']/b['volume_F_m3'])
nav={'geo':{'T_A':2.,'T_F':2.,'volume':100.},'v_tot':210.,'prop':{},
     't':[0,10],'v':[1,1],'marge_secu':.25,'marge_batterie':.1,
     'fenetre_lissage_s':60.,'h_tot':4.}
_, vf, vh = comparaison_volumes(nav, scenario, dim)[-1]
assert (vf,vh) == (b['volume_F_m3'],b['volume_H_m3'])
for m,v,n in [(1.99,2.99,0),(2.,2.99,1),(1.99,3.,1),(2.,3.,2),(None,None,0)]:
    a=alertes_propulsives({'facteur_masse':m,'facteur_volume':v})
    assert len(a)==n
    assert any('Masse' in x for x in a)==(m is not None and m>=2)
    assert any('Volume' in x for x in a)==(v is not None and v>=3)
# Le raccord utilisateur conserve les autres avertissements et ne bloque pas.
with patch('sorties.main', return_value=dim.copy()):
    d=dimensionner_etude(nav,scenario)
    assert d['comparaison_propulsive']==b and d['convergence']
    assert d['avertissements'][0]=='Alerte existante'
fort=dict(dim, Kwhbatterie_Paul=10000., avertissements=['Alerte existante'])
with patch('sorties.main', return_value=fort):
    d=dimensionner_etude(nav,scenario)
    assert d['convergence'] and len(d['avertissements'])==3
    assert any('Masse' in x for x in d['avertissements'])
    assert any('Volume' in x for x in d['avertissements'])
print('Bilan propulsif, seuils inclusifs, raccord et volumes : OK')
