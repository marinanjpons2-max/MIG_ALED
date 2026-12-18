"""Page 4 : paramètres physiques, profils et étude des constantes de temps PAC."""
from pathlib import Path
import hashlib
import re
import copy
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from dynamique_pac.parametres import commande, pac, batterie, moteur, parametres
from dynamique_pac.raccord import (lire_profil_puissance, verifier_profil, verifier_parametres,
                                   verifier_configuration, capacite_batterie_nominale_kwh)
from dynamique_pac.main import lancer_etude, tableaux
from dynamique_pac.simulation import verifier_fichiers
from dynamique_pac.parametres_maritimes import configuration_reference

GROUPES = [
    ('Commande et asservissement', commande, {'Omega_n':'Vitesse nominale (rad/s)','epsilon':'Erreur relative tolérée (fraction)','T_s':'Période MLI (s)','tau_filtre':'Temps du filtre (s)','w_c':'Pulsation PI DC (rad/s)','w_cc':'Pulsation PI courant moteur (rad/s)','wc_Om2':'Pulsation limite boucle vitesse (rad/s)'}),
    ('Pile à combustible et boost', {k:v for k,v in pac.items() if k!='tau_pac'}, {'E_0':'Tension à vide de la PAC (V)','R_d':'Résistance dynamique PAC (Ω)','L':'Inductance boost (H)'}),
    ('Batterie', batterie, {'SoC_0':'SoC initial (fraction)','SoC_min':'SoC minimal (fraction)','SoC_max':'SoC maximal (fraction)','Q_Ah':'Capacité électrique (Ah)','kappa_1':'Tension à vide, constante (V)','kappa_2':'Dépendance au SoC (V)','R_0':'Résistance batterie (Ω)'}),
    ('Moteur et mécanique', moteur, {'J':'Inertie ramenée sur arbre (kg·m²)','f':'Frottement visqueux (N·m·s/rad)','C_max':'Couple maximal (N·m)','C_n':'Couple nominal (N·m)','k':'Constante de couple (N·m/A)','L_m':'Inductance rotor (H)','R_m':'Résistance rotor (Ω)'}),
    ('Limites constructeur et modèle réduit', {k:parametres[k] for k in ('I_pac_lim','I_bat_decharge_lim','I_bat_charge_lim','antiwindup_reduit','T_aw')}, {'I_pac_lim':'Courant PAC maximal (A ; inf si inconnu)','I_bat_decharge_lim':'Courant de décharge maximal (A ; inf si inconnu)','I_bat_charge_lim':'Courant de charge maximal (A ; inf si inconnu)','antiwindup_reduit':'Anti-windup réduit (0 ou 1)','T_aw':'Temps de back-calculation (s)'})
]
EXEMPLE='t,P\n0,0\n5,200\n10,880\n15,880\n20,200\n'


def _indices(n, maximum=6000):
    return np.unique(np.linspace(0,n-1,min(n,maximum),dtype=int))


def _graphe(etude, courbes, titre, unite, bornes=None):
    # Un graphique par tau, comme main ; sous-échantillonnage exclusivement visuel.
    for tau,r in etude.items():
        fig=go.Figure()
        for cle,tc,label,facteur in courbes:
            x=np.asarray(r[tc]); y=np.asarray(r[cle]); ii=_indices(len(x))
            fig.add_trace(go.Scatter(x=x[ii],y=facteur*y[ii],name=label,mode='lines'))
        if bornes is not None:
            for b,nom in bornes:
                fig.add_hline(y=b,line_dash='dash',annotation_text=nom)
        fig.update_layout(title='{} — τ = {:g} s'.format(titre,tau),xaxis_title='Temps (s)',yaxis_title=unite,template='plotly_white',height=330,margin=dict(l=20,r=20,t=55,b=35))
        st.plotly_chart(fig,use_container_width=True)


def afficher_resultats_dyn(etude,p):
    st.header('Résultats MATLAB')
    for nom,tab in tableaux(etude).items():
        with st.expander(nom.capitalize(), expanded=True):
            st.dataframe(tab,use_container_width=True)
    tab=pd.concat(tableaux(etude),names=['Catégorie','Indicateur'])
    st.download_button('Télécharger les tableaux comparatifs (CSV)',tab.to_csv(sep=';',decimal=',').encode('utf-8-sig'),file_name='resultats_etude_tau.csv',mime='text/csv')
    for titre,courbes,unite in [
        ('Courants',[('I_pac','t_I_pac','PAC',1),('I_bat','t_I_bat','Batterie',1)],'A'),
        ('Tensions',[('U_pac','t_U_pac','PAC',1),('U_bat','t_U_bat','Batterie',1)],'V'),
        ('Puissances',[('P_pac','t_P_pac','PAC',1),('P_bat','t_P_bat','Batterie',1)],'W'),
        ('État de charge',[('SoC','t_SoC','SoC',100)],'%'),
        ('Suivi de vitesse',[('Omega_ref','t_vitesse','Consigne',1),('Omega_mes','t_vitesse','Mesurée',1)],'rad/s'),
        ('Erreur de vitesse',[('erreur','t_vitesse','Erreur',1)],'rad/s')]:
        with st.expander(titre):
            _graphe(etude,courbes,titre,unite,[(100*p['SoC_min'],'SoC min'),(100*p['SoC_max'],'SoC max')] if titre=='État de charge' else None)
    if all(r.get('mode')=='long_trajet' for r in etude.values()):
        with st.expander('Contrôle des bilans du modèle réduit'):
            noms={'E_frottement':'Frottement (J)','E_joule_m':'Pertes Joule moteur (J)','E_joule_bat':'Pertes Joule batterie (J)','Delta_E_cinetique':'Variation énergie cinétique (J)','residu_energie':'Résidu bilan moteur (J)','residu_energie_bat':'Résidu bilan batterie (J)'}
            st.dataframe(pd.DataFrame({f'{tau:g} s':{label:r.get(k) for k,label in noms.items()} for tau,r in etude.items()}))
    if any(not r['SoC_valide'] for r in etude.values()): st.warning('Au moins une simulation ne respecte pas les bornes du SoC.')


def afficher_dynamique():
    st.title('Simulation dynamique PAC – batterie')
    ss=st.session_state; memo=ss.setdefault('brouillon_dynamique',{})
    cnav=ss.get('scenario',{}).get('configuration_matlab')
    c1,c2=st.columns(2)
    charge=None
    if c1.button('Charger la référence forte puissance'):
        charge=configuration_reference(ss.get('navire',{}).get('P_n'))
    if c2.button('Charger les paramètres de l’étude maritime (page 2)',disabled=cnav is None or not ss.get('etude_validee',False)):
        charge=copy.deepcopy(cnav)
    if charge is not None:
        for k,v in charge['parametres'].items():
            if k!='tau_pac': memo[k]=str(v); ss['dyn_'+k]=str(v)
        mapping={'N':charge['nombre_chaines'],'Pn':charge['puissance_nominale_pac_W'],'tol':100*charge['tolerance_energie_propulsive'],
                 'tau':str(charge['parametres']['tau_pac']),'dossier':charge.get('dossier_matlab') or '',
                 'pas_profil':charge.get('pas_profil') or '', 'pas_max':charge['pas_max_reduit'],
                 'k_Q_charge':charge['parametres'].get('k_Q_charge',''), 'etaquai':100*charge.get('rendement_recharge_quai',1.)}
        for k,v in mapping.items(): memo[k]=str(v); ss['dyn_'+k]=str(v)
        memo['mode']=charge['mode']; ss['dyn_mode']=charge['mode']
        memo['tau_navire']=float(charge['parametres']['tau_pac']); ss['dyn_tau_navire']=memo['tau_navire']
        if ss.get('etude_validee') and ss.get('navire',{}).get('t') is not None:
            memo['source']='Profil mécanique du navire (page 2)'; ss['dyn_source']=memo['source']
    def widget(k,fun,label,default,**kwargs):
        key='dyn_'+k
        if key not in ss: ss[key]=memo.get(k,default)
        x=fun(label,key=key,**kwargs); memo[k]=x; return x
    def txt(k,label,default): return widget(k,st.text_input,label,str(default))
    def nombre(x): return float(str(x).strip().replace(',','.'))
    def select(k,label,options,default): return widget(k,st.selectbox,label,default,options=options)
    erreurs=[]; p={}
    st.header('1. Caractéristiques de la chaîne de propulsion')
    for titre,refs,labels in GROUPES:
        with st.expander(titre):
            cols=st.columns(2)
            for i,(k,v) in enumerate(refs.items()):
                with cols[i%2]:
                    raw=txt(k,labels[k]+' — '+k,v)
                    try: p[k]=nombre(raw)
                    except ValueError: erreurs.append(k+' : nombre invalide.')
    with st.expander('Couple de charge et raccord maritime'):
        kq=txt('k_Q_charge','k_Q_charge (N·m/(rad/s)² ; vide = C_n / Omega_n²)','')
        if kq.strip():
            try: p['k_Q_charge']=nombre(kq)
            except ValueError: erreurs.append('k_Q_charge invalide.')
        Nraw=txt('N','Nombre de chaînes identiques en parallèle',1)
        Pnraw=txt('Pn','Puissance nominale de la PAC par chaîne (W ; requise pour le raccord maritime)','')
        tolraw=txt('tol','Tolérance maximale de suivi de vitesse et d’énergie propulsive (%)',5)
        etaraw=txt('etaquai','Rendement de recharge à quai (%)',100)
        st.warning('Vérifier que la puissance nominale et les paramètres correspondent au profil testé. La référence forte puissance est une similitude, non une fiche constructeur.')
    st.header('2. Constantes de temps et modèle')
    raw=txt('tau','Constantes de temps PAC à tester (s ; séparées par espaces ou points-virgules ; décimales avec un point)','1 5 10')
    try:
        taus=[float(x) for x in re.split(r'[\s;,]+',raw.strip()) if x]
        if not taus or len(taus)!=len(set(taus)) or any(not np.isfinite(x) or x<=0 for x in taus): raise ValueError()
    except ValueError:
        taus=[]; erreurs.append('Constantes de temps positives, finies et distinctes requises.')
    mode=select('mode','Modèle MATLAB',['long_trajet','transitoire'],'long_trajet')
    with st.expander('Dossier MATLAB et pas de calcul'):
        dossier=txt('dossier','Dossier contenant les modèles et scripts MATLAB (chemin absolu ou vide pour dossier fourni)','')
        pprof=txt('pas_profil','Pas maximal du profil (s ; vide = automatique)','')
        pmax=txt('pas_max','Pas maximal du solveur réduit (s)',1.0)
        try:
            pas_profil=nombre(pprof) if pprof.strip() else None; pas_max=nombre(pmax)
            if (pas_profil is not None and (not np.isfinite(pas_profil) or pas_profil<=0)) or not np.isfinite(pas_max) or pas_max<=0: raise ValueError()
        except ValueError:
            erreurs.append('Les pas doivent être strictement positifs et finis.'); pas_profil=None; pas_max=1.
    if mode=='transitoire': st.warning('Modèle précis à très petit pas fixe : réserver aux trajets courts.')
    if taus:
        if memo.get('tau_navire') not in taus:
            memo['tau_navire']=taus[0]; ss.pop('dyn_tau_navire',None)
        tau_navire=select('tau_navire','Constante de temps retenue pour l’étude maritime (page 2)',taus,taus[0])
    else: tau_navire=1.
    p['tau_pac']=tau_navire
    try: p=verifier_parametres(p)
    except (ValueError,TypeError) as e: erreurs.append(str(e))
    try:
        st.write('Puissance moteur nominale par chaîne (W) : {:.3g} ; capacité batterie nominale (kWh) : {:.3g}'.format(p['C_n']*p['Omega_n'],capacite_batterie_nominale_kwh(p)))
    except (KeyError,ValueError,TypeError): pass
    cfg=dict(parametres=p,nombre_chaines=Nraw,puissance_nominale_pac_W=Pnraw,tolerance_energie_propulsive=tolraw,mode=mode,dossier_matlab=dossier.strip() or None,pas_profil=pas_profil,pas_max_reduit=pas_max)
    st.header('3. Profil temps – puissance')
    source=select('source','Source du profil par chaîne',['Saisie CSV','Importer un CSV','Profil mécanique du navire (page 2)'],'Saisie CSV')
    t=P=None; erreur_profil=None
    try:
        if source=='Profil mécanique du navire (page 2)':
            nav=ss.get('navire');
            if not ss.get('etude_validee') or not nav or nav.get('t') is None: raise ValueError('Valider un navire et son profil sur la page 2 d’abord.')
            from chaine_puissance import puissance_moteur_diesel_tab
            N=nombre(Nraw)
            if N<1 or N!=int(N): raise ValueError('Nombre de chaînes entier positif requis.')
            geo=ss.get('navir_H2',{}).get('geo_H',nav['geo'])
            t=np.asarray(nav['t']); t=t-t[0]; P=np.asarray(puissance_moteur_diesel_tab(geo,nav['prop'],nav['v']))/N
            t,P=verifier_profil(t,P)
        else:
            unite=select('unite','Unité du profil de puissance',['W','kW'],'W')
            if source=='Saisie CSV':
                texte=widget('profil',st.text_area,'Profil (deux colonnes : t en s, P dans l’unité choisie)',EXEMPLE,height=160)
            else:
                f=st.file_uploader('CSV du profil de puissance',type=['csv'],key='dyn_upload')
                if f is not None: memo['csv_importe']=f.getvalue().decode('utf-8-sig')
                texte=memo.get('csv_importe','')
                if not texte: raise ValueError('Importer un CSV.')
            t,P=lire_profil_puissance(texte,unite)
        ii=_indices(len(t)); st.line_chart(pd.DataFrame({'Puissance propulsive (W)':P[ii]},index=pd.Index(t[ii],name='Temps (s)')))
        st.write('Durée (s) : {:.3g} | Pic de puissance par chaîne (W) : {:.3g}'.format(t[-1],max(P)))
    except Exception as e: erreur_profil=str(e); st.warning(erreur_profil)
    if erreurs: st.error('\n'.join(erreurs))
    # La configuration est indépendante du profil de test. L’étude maritime utilise son propre profil.
    st.header('4. Calcul et raccordement à l’étude principale')
    if st.button('Enregistrer cette configuration pour le navire (page 2)',disabled=bool(erreurs)):
        try:
            cfg.update(nombre_chaines=nombre(Nraw),puissance_nominale_pac_W=nombre(Pnraw),tolerance_energie_propulsive=nombre(tolraw)/100,rendement_recharge_quai=nombre(etaraw)/100)
            p,N,Pn,tol=verifier_configuration(cfg)
            cfg.update(parametres=p,nombre_chaines=N,puissance_nominale_pac_W=Pn,tolerance_energie_propulsive=tol)
            ss['configuration_matlab']=copy.deepcopy(cfg)
            # Le choix du moteur d’étude reste explicite, sur la page 2.
            if ss.get('scenario',{}).get('methode_hybride')=='MATLAB':
                ss['etude_validee']=False; ss.pop('resultats',None); ss.pop('navir_H2',None)
            st.success('Configuration enregistrée. Page 2, scénario énergie : choisir Configuration enregistrée page 4 et valider à nouveau.')
        except (ValueError,TypeError,KeyError) as e: st.error('Configuration maritime : '+str(e))
    if ss.get('configuration_matlab'):
        c=ss['configuration_matlab']; st.write('Configuration maritime enregistrée : {} chaîne(s), τ = {:g} s, modèle {}.'.format(c['nombre_chaines'],c['parametres']['tau_pac'],c['mode']))
    signature=None
    if t is not None and P is not None and not erreurs:
        signature=hashlib.sha256(repr((p,taus,mode,pas_profil,pas_max,dossier)).encode()+t.tobytes()+P.tobytes()).hexdigest()
    if ss.get('signature_dynamique')!=signature: ss.pop('resultats_dynamique',None)
    if st.button('Lancer les simulations pour tous les τ',disabled=bool(erreurs or erreur_profil)):
        ss.pop('resultats_dynamique',None)
        try:
            verifier_fichiers(mode,dossier.strip() or None)
            progression=st.progress(0.)
            with st.spinner('Simulation MATLAB...'):
                etude=lancer_etude(t,P,p,taus,mode,pas_profil=pas_profil,pas_max_reduit=pas_max,dossier_matlab=dossier.strip() or None,progression=lambda i,n:progression.progress(i/n))
            ss['resultats_dynamique']=etude; ss['signature_dynamique']=signature
            st.success('Simulations terminées.')
        except Exception as e: st.error('Simulation interrompue : '+type(e).__name__+' : '+str(e))
    if ss.get('resultats_dynamique'): afficher_resultats_dyn(ss['resultats_dynamique'],p)
