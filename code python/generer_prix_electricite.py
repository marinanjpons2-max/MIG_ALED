"""Construit les CSV actifs à partir des propositions validées (€/kWh constants 2024)."""
import csv
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / 'data'
from scenarios_energie import prix_hydro_reference
OPTIONS = ('Bas', 'Central', 'Haut')

def generer_hydro():
    series={(s,p):prix_hydro_reference(s,p) for s in range(1,6) for p in OPTIONS}
    colonnes=['Année']+[f'S{s} - {p} (€/kWh)' for s,p in series]
    with (DATA/'prix_elec_hydro.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(colonnes)
        for an in sorted(series[1,'Bas']):
            w.writerow([an]+[format(q[an],'.6f') for q in series.values()])

def generer_quai():
    with (DATA/'prix_elec_quai_proposition.csv').open(encoding='utf-8-sig', newline='') as f:
        source=list(csv.DictReader(f))
    with (DATA/'prix_elec_quai.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['Année','Optimiste (€/kWh)','Neutre (€/kWh)','Pessimiste (€/kWh)'])
        for r in source:
            w.writerow([r['annee'],r['contrat_bas'],r['scenario1'],r['contrat_haut']])

if __name__ == '__main__':
    generer_hydro(); generer_quai()
