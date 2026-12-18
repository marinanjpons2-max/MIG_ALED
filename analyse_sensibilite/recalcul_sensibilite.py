"""Rejoue exactement les écarts de coûts annuels de production H2 sur les bilans
physiques historiques V16 (sans MATLAB). Aucune simulation hydrodynamique ni
modification du partage imposé. LCC et autres postes restent inchangés.
Usage depuis Interface : python analyse_sensibilite/recalcul_sensibilite.py
"""
from pathlib import Path
import sys
import math
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'code python'))
from parametres import references_navires, facteur_charge_production, prix_reference, lire_prix, parametre_production
from LCC import CalculateurLCC
from scenarios_energie import jalons_capex, capex_annuel, prix_hydro_reference, TRAJECTOIRES_CAPEX

NAV = references_navires()
RATE = parametre_production('taux_financement_h2_reel')
MARKET = ('Bas','Central','Haut')
OLD = pd.read_csv(HERE/'prix_elec_V17.csv').set_index('Année')
YEARS = list(range(2027,2051))
OUT = HERE/'resultats_V18'
OUT.mkdir(exist_ok=True)
PLOT = OUT/'figures'; PLOT.mkdir(exist_ok=True)
NOMS = {'gros_porte_conteneur_apl_vanda':'Porte-conteneurs','cruise_ferry_stavangerfjord':'Cruise ferry',
        'petit_cargo_ship':'Petit cargo','ferry_navette':'Ferry navette',
        'chalutier_hauturier_16_30_m':'Chalutier hauturier','barge_fluviale':'Barge fluviale','tanker_lng':'Tanker LNG'}
AXES = ['Prix électricité pour H₂','Prix électricité à quai','Prix H₂ – électrolyseur','Prix fioul MGO',
        'Évolution de la pile','Évolution des batteries','Taux d’actualisation','Impact climatique du mix']
BLUE,ORANGE,DARK = '#247ba0','#cf853e','#223b4a'
COLORS = ['#247ba0','#b05c36','#27866b','#8063a1','#c28e25','#777d29','#ac527a']
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.labelcolor':DARK,'text.color':DARK,'xtick.color':DARK,'ytick.color':DARK,
                     'font.family':'DejaVu Sans','svg.fonttype':'none','savefig.facecolor':'white'})


def prix_h2(p, capex, vie, maintenance, financement, cf):
    model=CalculateurLCC({},None,[],taux_i=financement,prix_elec_kwh=p,duree_vie_usine=vie,
                        facteur_charge=cf,capex_electrolyseur_kw=capex,maintenance_electrolyseur_fraction=maintenance,
                        duree_vie_liquefacteur=parametre_production('vie_liquefacteur'))
    model.calculer_prix_h2_par_kwh()
    return model.detail_prix_h2['prix_h2_eur_kg']


def recalculer(file):
    d=pd.read_csv(file,sep=';')
    for idx,r in d.iterrows():
        T=NAV[r.navire]['T_vie']; i=r.taux_actualisation
        v,maint=r.vie_electrolyseur_ans,r.maintenance_electrolyseur_fraction
        old_capex=r.capex_electrolyseur_kw
        marche=r.variante if r.axe=='Prix électricité pour H₂' else 'Central'
        trajectoire=('Optimiste' if 'Bas' in r.variante else 'Pessimiste') if r.axe in ('Prix H₂ – électrolyseur','CAPEX électrolyseur') else 'Neutre'
        c0,c1=jalons_capex(trajectoire)
        cf=facteur_charge_production(3)
        new_elec=prix_hydro_reference(3,marche)
        def old(a):
            p=OLD.loc[min(a,2050),f'S3 - {marche} (€/kWh)']+.015
            return prix_h2(p,old_capex,v,maint,i,cf)
        def new(a):
            p=new_elec[min(a,2050)]
            return prix_h2(p,capex_annuel(a,c0,c1),v,maint,RATE,cf)
        # Vérification des deux prix stockés : garantit la reconstruction V16.
        assert math.isclose(old(2027),r.prix_H2_2027_eur_kg,abs_tol=1e-8), (r.navire,r.axe,r.variante,old(2027),r.prix_H2_2027_eur_kg)
        assert math.isclose(old(2050),r.prix_H2_2050_ou_fin_eur_kg,abs_tol=1e-8)
        delta=0.
        for t in range(math.ceil(T)):
            f=min(1.,T-t); a=2027+t
            delta+=r.H2_kg_an*f*(new(a)-old(a))/(1+i)**(t+f)
        d.loc[idx,'cout_H_actualise_eur']=r.cout_H_actualise_eur+delta
        d.loc[idx,'delta_cout_eur']=r.cout_H_actualise_eur+delta-r.cout_F_actualise_eur
        d.loc[idx,'cout_abattement_eur_t']=(r.cout_H_actualise_eur+delta-r.cout_F_actualise_eur)/r.CO2_evite_t if r.CO2_evite_t>0 else np.nan
        d.loc[idx,'capex_electrolyseur_kw']=c0
        d.loc[idx,'capex_electrolyseur_2050_kw']=c1
        d.loc[idx,'trajectoire_capex']=trajectoire
        d.loc[idx,'taux_financement_h2']=RATE
        d.loc[idx,'prix_elec_H2_2050_eur_kwh']=new_elec[2050]
        d.loc[idx,'prix_H2_2027_eur_kg']=new(2027)
        d.loc[idx,'prix_H2_2050_ou_fin_eur_kg']=new(2050)
        if r.axe=='Référence':
            d.loc[idx,'hypothese']='S3, prix centraux, CAPEX neutre, actualisation LCC 3,2 %, financement 5 %'
        elif r.axe in ('Prix H₂ – électrolyseur','CAPEX électrolyseur'):
            d.loc[idx,'hypothese']=f'{trajectoire}: {c0:g} → {c1:g} €/kW ; {v:g} ans ; {maint:.1%}/an'
        elif r.axe=='Taux d’actualisation':
            d.loc[idx,'hypothese']=f'Actualisation LCC {i:.0%} ; financement H2 {RATE:.1%}'
    return d


def save(fig,name):
    for fmt in ('png','svg'):
        fig.savefig(PLOT/f'{name}.{fmt}',dpi=200 if fmt=='png' else None,bbox_inches='tight',pad_inches=.13)
    plt.close(fig)


def echelle(ax,axis='x'):
    ax.grid(axis=axis,color='#e5e9ec',linewidth=.8)
    ax.set_axisbelow(True)


def bornes(d):
    ref=d.loc[d.axe=='Référence','cout_abattement_eur_t'].iloc[0]
    b=[]
    for axe in AXES:
        vals=d.loc[d.axe==axe,'cout_abattement_eur_t'].dropna()
        # Pour min/max de l'intervalle de sensibilité, le central est aussi une valeur admissible.
        b.append((axe,min(ref,vals.min()),max(ref,vals.max())))
    return ref,sorted(b,key=lambda x:x[2]-x[1])


def tornades(d):
    summary=[]
    for n,g in d.groupby('navire',sort=False):
        ref,b=bornes(g)
        fig,ax=plt.subplots(figsize=(11.5,5.6));fig.subplots_adjust(left=.30,right=.80,bottom=.18,top=.88)
        labels=[x[0] for x in b]; lo=np.array([x[1] for x in b]);hi=np.array([x[2] for x in b])
        y=np.arange(len(b))
        echelle(ax)
        ax.barh(y,ref-lo,left=lo-ref,height=.59,color=BLUE)
        ax.barh(y,hi-ref,left=0,height=.59,color=ORANGE)
        ax.axvline(0,color=DARK,lw=1.2)
        ax.set_yticks(y,labels)
        ax.set_xlabel('Écart au coût de référence (€/tCO₂eq)')
        mn,mx=(lo-ref).min(),(hi-ref).max(); pad=max((mx-mn)*.07,1e-6); ax.set_xlim(mn-pad,mx+pad)
        ax.set_title(NOMS[n],fontsize=18,fontweight='bold',pad=18)
        for j,(a,b_) in enumerate(zip(lo,hi)):
            ax.text(1.025,j,f'{a:,.1f}'.replace(',',' ').replace('.',','),transform=ax.get_yaxis_transform(),ha='left',va='center',fontsize=10)
            ax.text(1.20,j,f'{b_:,.1f}'.replace(',',' ').replace('.',','),transform=ax.get_yaxis_transform(),ha='left',va='center',fontsize=10)
        for x,t in [(1.025,'Min.'),(1.20,'Max.')]:
            ax.text(x,1.015,t,transform=ax.transAxes,fontweight='bold',fontsize=10)
        ax.legend(handles=[Patch(color=BLUE,label='Baisse'),Patch(color=ORANGE,label='Hausse')],loc='upper center',bbox_to_anchor=(.5,-.17),ncol=2,frameon=False)
        save(fig,n)
        summary.append({'navire':n,'libelle':NOMS[n],'min_eur_t':lo.min(),'reference_eur_t':ref,'max_eur_t':hi.max()})
    return pd.DataFrame(summary)


def global_figure(s):
    s=s.sort_values('reference_eur_t')
    fig,ax=plt.subplots(figsize=(10.5,5.4)); y=np.arange(len(s))
    echelle(ax)
    ax.barh(y,s.reference_eur_t-s.min_eur_t,left=s.min_eur_t,color=BLUE,height=.48)
    ax.barh(y,s.max_eur_t-s.reference_eur_t,left=s.reference_eur_t,color=ORANGE,height=.48)
    ax.scatter(s.reference_eur_t,y,color=DARK,s=30,zorder=3,label='Réf.')
    ax.set_yticks(y,s.libelle); ax.set_xlabel('Coût d’abattement (€/tCO₂eq)')
    ax.set_title('Tous les bateaux',fontsize=18,fontweight='bold')
    ax.axvline(0,color=DARK,lw=.8)
    ax.legend(handles=[Patch(color=BLUE,label='Min. – réf.'),Patch(color=ORANGE,label='Réf. – max.'),Line2D([],[],marker='o',color=DARK,linestyle='None',label='Réf.')],loc='upper center',bbox_to_anchor=(.5,-.12),ncol=3,frameon=False)
    save(fig,'Tous_les_bateaux')


def comparaison(s):
    s=s.sort_values('reference_eur_t')
    fig,ax=plt.subplots(figsize=(9,4.6))
    echelle(ax)
    ax.barh(s.libelle,s.reference_eur_t,color=BLUE,height=.6)
    ax.set_xlabel('Coût d’abattement de référence (€/tCO₂eq)');ax.set_title('Coûts de référence',fontsize=17,fontweight='bold')
    save(fig,'comparaison_references')


def courbes(d,part):
    fig,ax=plt.subplots(figsize=(10,5.4))
    for (n,g),c in zip(d.groupby('navire',sort=False),COLORS):
        if part:
            x=g.part_batterie*100
        else:
            g=g[g.axe.isin(['Référence','Taux d’actualisation'])].sort_values('taux_actualisation')
            x=g.taux_actualisation*100
        ax.plot(x,g.cout_abattement_eur_t,marker='o',ms=3,lw=1.6,color=c,label=NOMS[n])
    echelle(ax,'both')
    ax.set_ylabel('Coût d’abattement (€/tCO₂eq)')
    if part:
        ax.set_xlabel('Part de la demande électrique assurée par les batteries (%)')
        ax.set_xscale('symlog',linthresh=.1)
        ax.set_xticks([0,.1,.5,1,2,5,10,20,50,100],['0','0,1','0,5','1','2','5','10','20','50','100'])
        ax.set_yscale('log' if d.cout_abattement_eur_t.dropna().min()>0 else 'symlog')
        ax.set_ylabel('Coût d’abattement (€/tCO₂eq, échelle log)')
        ax.set_xlabel('Part batterie (%) — échelle semi-logarithmique')
        ax.set_title('Partage pile – batterie',fontsize=17,fontweight='bold')
    else:
        ax.set_xlabel('Taux d’actualisation réel (%)')
        ax.axvline(3.2,color=DARK,lw=.9,ls='--')
        ax.set_title('Taux d’actualisation',fontsize=17,fontweight='bold')
    ax.legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,-.16),frameon=False)
    save(fig,'partage_pile_batterie' if part else 'actualisation')


def prix_figures():
    records=[]
    mixes={1:'S1 – S2 : mix français',3:'S3 : 50/50',4:'S4 : solaire',5:'S5 : éolien'}
    for mix in range(1,6):
        for marche in MARKET:
            elec=prix_hydro_reference(mix,marche)
            cf=facteur_charge_production(mix)
            for tech in TRAJECTOIRES_CAPEX:
                c0,c1=jalons_capex(tech)
                for an,p in elec.items():
                    cap=capex_annuel(an,c0,c1)
                    records.append(dict(annee=an,mix=mix,marche=marche,trajectoire_CAPEX=tech,CAPEX_EUR_kW=cap,
                           CF=cf,electricite_H2_EUR_MWh=p*1000,H2_liquide_EUR_kg=prix_h2(p,cap,20,.05,RATE,cf)))
    table=pd.DataFrame(records)
    table.to_csv(OUT/'trajectoires_H2_electricite.csv',index=False,sep=';',encoding='utf-8-sig')
    s=pd.read_csv(HERE.parent/'data/prix_elec_quai.csv');mgo=pd.read_csv(HERE.parent/'data/prix_mgo.csv')
    s.to_csv(OUT/'trajectoires_quai.csv',index=False);mgo.to_csv(OUT/'trajectoires_fioul.csv',index=False)
    fig,axs=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for mix,c in zip(mixes,COLORS):
        g=table[table.mix==mix]; el=g.groupby('annee').electricite_H2_EUR_MWh.agg(['min','max'])
        central=g[(g.marche=='Central')&(g.trajectoire_CAPEX=='Neutre')]
        axs[0,0].plot(central.annee,central.electricite_H2_EUR_MWh,color=c,label=mixes[mix])
        axs[0,0].fill_between(el.index,el['min'],el['max'],color=c,alpha=.12)
        h=g.groupby('annee').H2_liquide_EUR_kg.agg(['min','max'])
        axs[1,0].plot(central.annee,central.H2_liquide_EUR_kg,color=c,label=mixes[mix])
        axs[1,0].fill_between(h.index,h['min'],h['max'],color=c,alpha=.12)
    for col,c,label in zip(s.columns[1:],(BLUE,DARK,ORANGE),('Bas','Central','Haut')):
        axs[0,1].plot(s.iloc[:,0],s[col]*1000,color=c,label=label)
    for j,col in enumerate(mgo.columns[1:]):
        axs[1,1].plot(mgo.iloc[:,0],mgo[col],color=(BLUE,DARK,ORANGE)[j%3],ls='-' if j<3 else '--',label=col.split(' (')[0])
    for ax,t,unit in zip(axs.ravel(),['Électricité pour H₂','Électricité à quai','Hydrogène liquide','Fioul MGO'],['€/MWh','€/MWh','€/kg','€/MWh PCI']):
        ax.set_title(t,fontweight='bold');ax.set_ylabel(unit);ax.set_xlim(2027,2050);ax.set_xticks([2027,2030,2035,2040,2045,2050])
        echelle(ax,'both');ax.legend(fontsize=8,frameon=True,facecolor='white',framealpha=.95,loc='best')
    fig.suptitle('Trajectoires de prix 2027–2050 — plages min.–max.',fontsize=15,fontweight='bold')
    save(fig,'trajectoires_prix_energie')
    # 9 trajectoires de H2 pour chacun des quatre cas économiques distincts.
    fig,axs=plt.subplots(2,2,figsize=(11.7,8),layout='constrained')
    for mix,ax in zip(mixes,axs.ravel()):
        g=table[table.mix==mix]
        for j,marche in enumerate(MARKET):
            for k,tech in enumerate(TRAJECTOIRES_CAPEX):
                q=g[(g.marche==marche)&(g.trajectoire_CAPEX==tech)]
                ax.plot(q.annee,q.H2_liquide_EUR_kg,color=(BLUE,DARK,ORANGE)[j],ls=(':','-','--')[k],lw=1.5)
        ax.set_title(mixes[mix],fontweight='bold');ax.set_ylabel('€/kg H₂ liquide');echelle(ax,'both')
        ax.set_xticks([2027,2030,2035,2040,2045,2050])
    fig.legend(handles=[Line2D([],[],color=c,label='Élec. '+m.lower()) for c,m in zip((BLUE,DARK,ORANGE),MARKET)]+
            [Line2D([],[],color=DARK,ls=ls,label='CAPEX '+t.lower()) for ls,t in zip((':','-','--'),TRAJECTOIRES_CAPEX)],fontsize=9,ncol=3,frameon=False,loc='outside lower center')
    save(fig,'trajectoires_hydrogene_detail')
    # CAPEX du rapport
    fig,ax=plt.subplots(figsize=(8,4.5))
    for t,c in zip(TRAJECTOIRES_CAPEX,(ORANGE,DARK,BLUE)):
        c0,c1=jalons_capex(t);ax.plot(YEARS,[capex_annuel(y,c0,c1) for y in YEARS],color=c,label=t)
    ax.set_title('CAPEX des électrolyseurs',fontweight='bold');ax.set_ylabel('€/kW installé');echelle(ax,'both');ax.legend(frameon=False)
    save(fig,'trajectoires_CAPEX')


def main():
    d=recalculer(HERE/'base_V16_sensibilite.csv')
    p=recalculer(HERE/'base_V16_partage.csv')
    # Ancien format du drapeau tornade : pour les huit axes, retenir les vrais extrema.
    d['tornade']=False
    for (_,axe),g in d.groupby(['navire','axe']):
        if axe in AXES:
            d.loc[[g.cout_abattement_eur_t.idxmin(),g.cout_abattement_eur_t.idxmax()],'tornade']=True
    d.to_csv(OUT/'resultats_sensibilite.csv',sep=';',index=False,encoding='utf-8-sig')
    p.to_csv(OUT/'partage_force.csv',sep=';',index=False,encoding='utf-8-sig')
    s=tornades(d);s.to_csv(OUT/'min_max_bateaux.csv',sep=';',index=False,encoding='utf-8-sig')
    global_figure(s); comparaison(s);courbes(d,False);courbes(p,True);prix_figures()
    print(s.to_string(index=False))
    print(len(d),'variantes /',len(p),'partages,',p.cout_abattement_eur_t.isna().sum(),'non définis')
if __name__=='__main__':main()
