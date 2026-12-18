"""Page 3 : résultats isolés dans la session Streamlit."""
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go


def afficher_resultats():
    st.title('Résultats de l’étude')
    r=st.session_state.get('resultats')
    if r is None:
        st.info('Valider les paramètres et lancer le calcul complet sur la page 2.')
        return
    n=st.session_state['navire']; d=st.session_state['navir_H2']; a=r['acv']; sc=st.session_state['scenario']
    st.subheader(n['nom']+' | '+a['nom_comparaison'])
    c1,c2,c3=st.columns(3)
    c1.metric('Fioul — coût actualisé', '{:,.0f} €'.format(r['couts_fioul']))
    c2.metric('Hydrogène — coût actualisé', '{:,.0f} €'.format(r['couts_hydrogene']))
    c3.metric('CO₂eq évitées', '{:,.1f} t'.format(a['tonne_co2_evitee']))
    if r['cout_abattement'] is None:
        st.warning('Coût d’abattement non défini : aucune réduction nette des émissions.')
    else:
        st.metric('Coût d’abattement', '{:,.2f} €/tCO₂eq'.format(r['cout_abattement']))
    with st.expander('Dimensionnement technique',expanded=True):
        for w in d['avertissements']: st.warning(w)
        st.json({k:d[k] for k in ('Kwpile_Paul','Kwhbatterie_Paul','Pmoy_H','Pmoy_F','Puissance moteur diesel [kW]','Puissance moteur hydrogène [kW]','kg_réservoir_H_Paul','kg_réservoir_F_Paul','V_tot_Paul')})
    with st.expander('Bilan pile-batterie et recharge à quai',expanded=True):
        b=d['bilan_pile_batterie']
        st.write('Source : '+d.get('source_bilan','Historique'))
        st.metric('État de charge final', '{:.2%}'.format(b['soc_final']))
        st.metric('Énergie à quai par trajet', '{:.2f} kWh'.format(b['energie_quai_trajet_kwh']))
        st.metric('Part nette de l’énergie venant de la pile', '{:.2%}'.format(b['part_pile_nette']))
        if b.get('source')=='MATLAB / Stan':
            if 'energie_batterie_a_restituer_kwh' in b:
                st.write('Énergie à restituer à la batterie : {:.2f} kWh ; rendement de recharge : {:.1%} ; pertes de recharge : {:.2f} kWh.'.format(b['energie_batterie_a_restituer_kwh'],b['rendement_recharge_quai'],b['pertes_recharge_quai_kwh']))
            st.metric('Part nette de l’énergie venant de la batterie', '{:.2%}'.format(b['part_batterie_nette']))
            rows=[('Énergie PAC (kWh)',b['energie_pile_kwh']),('Énergie batterie décharge (kWh)',b['energie_batterie_decharge_kwh']),('Énergie batterie charge (kWh)',b['energie_batterie_charge_kwh']),('Énergie batterie nette (kWh)',b['energie_batterie_nette_kwh']),('Énergie totale nette (kWh)',b['energie_bus_kwh']),('Énergie propulsive réelle (kWh)',b['energie_propulsive_reelle_kwh']),('Énergie propulsive demandée (kWh)',b['energie_propulsive_demandee_kwh']),('Puissance PAC maximale (kW)',b['puissance_pile_max_kW']),('Puissance PAC nominale totale (kW)',b['puissance_nominale_pac_kW']),('Capacité batterie nominale totale (kWh)',b['capacite_nominale_batterie_kwh']),('Puissance batterie décharge max (kW)',b['puissance_batterie_decharge_max_kW']),('Puissance batterie charge max (kW)',b['puissance_batterie_charge_max_kW']),('Erreur relative RMS (%)',b['erreur_RMS_relative_pct'])]
            st.dataframe(pd.DataFrame(rows,columns=['Indicateur','Valeur']))
        st.json(b)
    with st.expander('Variations de tirant, de masse et de volume',expanded=True):
        from faisabilite_volumique import comparaison_volumes, comparaison_propulsive
        bilan=d["comparaison_propulsive"] if "comparaison_propulsive" in d else comparaison_propulsive(sc,d)
        c1,c2=st.columns(2)
        for colonne, libelle, cle in [(c1,"Masse H₂ / fioul","facteur_masse"),(c2,"Volume minimal H₂ / fioul","facteur_volume")]:
            valeur=bilan[cle]
            colonne.metric(libelle, f"×{valeur:.2f}" if valeur is not None else "Non défini")
        lignes=[{'Grandeur':k,'Initial (fioul)':f,'Hydrogène':h,'Variation absolue':h-f,'Variation (%)':100*(h-f)/f if f else None} for k,f,h in comparaison_volumes(n,sc,d)]
        f,h=bilan['masse_F_kg'],bilan['masse_H_kg']
        lignes.append({'Grandeur':'Masse appareil propulsif (kg)','Initial (fioul)':f,'Hydrogène':h,'Variation absolue':h-f,'Variation (%)':100*(h-f)/f if f else None})
        st.dataframe(pd.DataFrame(lignes))
    with st.expander('Analyse du cycle de vie',expanded=True):
        h=a['impacts_H']; f=a['impacts_F']
        data=pd.DataFrame([{'Impact':k,'Unité':h[k]['unite'],'Hydrogène':h[k]['valeur'],'Fioul':f[k]['valeur'],'H₂ / fioul (%)':100*h[k]['valeur']/f[k]['valeur'] if f[k]['valeur'] else None} for k in h])
        st.dataframe(data)
        fig=go.Figure([go.Bar(name='Fioul',x=data['Impact'],y=[100 if x!=0 else None for x in data['Fioul']],marker_color='#123B70'),go.Bar(name='Hydrogène',x=data['Impact'],y=data['H₂ / fioul (%)'],marker_color='#0086AF')]); fig.update_layout(barmode='group',yaxis_title='% de la référence fioul',template='plotly_white'); st.plotly_chart(fig,use_container_width=True)
        k=st.selectbox('Impact absolu à afficher',list(h),index=list(h).index('Climate change'))
        fig=go.Figure(go.Bar(x=['Fioul','Hydrogène'],y=[f[k]['valeur'],h[k]['valeur']],marker_color=['#123B70','#0086AF'])); fig.update_layout(yaxis_title=h[k]['unite'],template='plotly_white'); st.plotly_chart(fig,use_container_width=True)
        if any(f[k]['valeur']<0 or h[k]['valeur']<0 for k in h): st.warning('Impacts négatifs : prudence dans l’interprétation des ratios.')
        rapport=Path(a['rapport']).read_text(encoding='utf-8'); st.download_button('Télécharger le rapport ACV',rapport,file_name=Path(a['rapport']).name,mime='text/html')
        if st.checkbox('Afficher le rapport HTML dans la page'):
            components.html(rapport,height=850,scrolling=True)
    with st.expander('Analyse économique',expanded=True):
        l=r['resultats_LCC']; rows=[]
        st.metric('Électricité à quai achetée annuellement', '{:,.2f} kWh/an'.format(l['H']['energie_quai_annuelle']))
        st.dataframe(pd.DataFrame(l['H']['flux'])[['annee','energie_quai_kwh','prix_electricite_quai_eur_kwh','opex_electricite_quai']],use_container_width=True)
        df_h2=pd.DataFrame(l['H']['flux']).set_index('annee')
        st.subheader('Prix électriques effectivement utilisés (€/kWh)')
        st.line_chart(df_h2[['prix_electricite_hydro_eur_kwh','prix_electricite_quai_eur_kwh']])
        st.write('Actualisation réelle du navire : {:.1%} ; coût réel du capital H₂ : {:.1%}.'.format(sc['taux_actualisation'],df_h2['taux_financement_h2'].iloc[0]))
        st.subheader('CAPEX de l’électrolyseur (€/kW installé)')
        st.line_chart(df_h2[['capex_electrolyseur_kw']])
        st.subheader('Prix du fioul MGO (€/MWh PCI)')
        st.line_chart(pd.DataFrame(l['F']['flux']).set_index('annee')[['prix_mgo']]*1000)
        st.subheader('Coût de production de l’hydrogène liquide (€/kg)')
        st.line_chart(df_h2[['cout_elec_electrolyse_eur_kg','cout_fixe_electrolyse_eur_kg','cout_elec_liquefaction_eur_kg','cout_fixe_liquefaction_eur_kg','prix_h2_eur_kg']])
        for suffix,nom in [('F','Fioul'),('H','Hydrogène')]:
            x=l[suffix]; act=r['actualisation_'+suffix]
            rows.append({'Propulsion':nom,'CAPEX initial (€)':x['capex_initial'],'CAPEX équivalent (€/an)':x['capex_annuel'],'Remplacements actualisés (€)':act['remplacements_actualises'],'OPEX actualisés (€)':act['opex_actualise'],'Coût total actualisé (€)':act['cout_total_actualise'],'Coût par kWh mécanique (€)':x['cout_kwh']})
        st.dataframe(pd.DataFrame(rows))
        for suffix,nom in [('F','Fioul'),('H','Hydrogène')]:
            st.subheader(nom)
            x=l[suffix]; df=pd.DataFrame(x['flux']).set_index('annee'); st.dataframe(df)
            st.line_chart(df[['opex_fioul','opex_hydrogene','opex_electricite_quai','opex_maint','remplacements']])
            for w in x['avertissements']:
                if 'maintenance non chiffrée' in w: st.warning(w)
    with st.expander('Dictionnaires et coefficients de contrôle'):
        st.json({'COEFFICIENTSH':r['COEFFICIENTSH'],'COEFFICIENTSF':r['COEFFICIENTSF'],'resultats_LCC':r['resultats_LCC']})
