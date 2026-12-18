"""Contrôles des nouveaux scénarios et des unités de référence."""
import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'code python'))
from liens import coef
from interface import blocs_comparaison, BLOCS, ACV
from parametres import lire_profil
from maintenance import cout_intervention
args=(10,20,2,100,15,20000,4,3.3,8000,20,25,5,20000,30000,10,20,75,1000)
H,F=coef(*args)
assert math.isclose(H['hydrogene'],2000/33.3) and math.isclose(F['fioul'],14400)
for taille in (1,2):
 for mix in range(1,6):
  bh,bf=blocs_comparaison(taille,mix)
  assert bh['hydrogene']==BLOCS['impacts_hydrogene']['scenario'+str(mix)]
  assert bf['fioul']==BLOCS['impacts_autres_blocs']['fioulg' if taille==1 else 'fioulp']
  r=ACV(H,bh,F,bf,'test_v9_{}_{}'.format(taille,mix))
  assert math.isclose(r['impacts_H']['Climate change']['valeur'],sum(H[k]*bh[k]['Climate change']['valeur'] for k in H))
  assert math.isclose(r['impacts_F']['Climate change']['valeur'],sum(F[k]*bf[k]['Climate change']['valeur'] for k in F))
  Path(r['rapport']).unlink()
d={}; t,v=lire_profil('t,v\n0,1\n0,3\n10,4\n',d)
assert t==[0,10] and v==[2,4] and d['doublons']==1
assert cout_intervention('coque de bateau',1000,2,100)==0
print('10 combinaisons ACV, unités, doublons et maintenance : OK')
