"""Adaptation explicite d'une chaîne MATLAB à un navire (N chaînes identiques).
Aucune simulation lors de l'import. Unités natives MATLAB : W, J, s, A, V.
"""
import io
import numpy as np
import pandas as pd
from .parametres import parametres
from .stan import calculer
from consommation import hydrogene


def verifier_parametres(p):
    p = dict(p)
    if set(parametres)-set(p):
        raise ValueError('Paramètres manquants : '+', '.join(sorted(set(parametres)-set(p))))
    limites = ('I_pac_lim','I_bat_decharge_lim','I_bat_charge_lim')
    for k in parametres:
        x = float(p[k]); p[k] = x
        if k in limites:
            if np.isnan(x) or x < 0: raise ValueError(k+' : limite positive ou nulle requise.')
        elif k in ('SoC_0','SoC_min','SoC_max','epsilon','antiwindup_reduit'):
            if not np.isfinite(x) or not 0 <= x <= 1: raise ValueError(k+' : fraction entre 0 et 1 requise.')
        elif k == 'kappa_2':
            if not np.isfinite(x) or x<0: raise ValueError('kappa_2 : valeur positive ou nulle requise.')
        elif not np.isfinite(x) or x <= 0:
            # Le modèle réduit demande des paramètres dissipatifs strictement positifs.
            raise ValueError(k+' : valeur strictement positive et finie requise.')
    if p['antiwindup_reduit'] not in (0,1): raise ValueError('antiwindup_reduit doit valoir 0 ou 1.')
    if not 0 <= p['SoC_min'] < p['SoC_max'] <= 1 or not p['SoC_min'] <= p['SoC_0'] <= p['SoC_max']:
        raise ValueError('SoC_min < SoC_max et SoC_initial dans cet intervalle requis.')
    if p['C_max'] < p['C_n']: raise ValueError('Le couple maximal doit être supérieur ou égal au couple nominal.')
    if p['epsilon'] <= 0: raise ValueError('epsilon doit être strictement positif.')
    if 'k_Q_charge' in p:
        p['k_Q_charge']=float(p['k_Q_charge'])
        if not np.isfinite(p['k_Q_charge']) or p['k_Q_charge']<=0: raise ValueError('k_Q_charge doit être positif.')
    return p


def lire_profil_puissance(texte, unite='W'):
    if unite not in ('W','kW'): raise ValueError('Unité de puissance inconnue.')
    texte=texte.strip().lstrip('\ufeff')
    if not texte: raise ValueError('Profil vide.')
    sep=';' if ';' in texte.splitlines()[0] else ','
    df=pd.read_csv(io.StringIO(texte),sep=sep,decimal=',' if sep==';' else '.')
    if len(df.columns)!=2: raise ValueError('CSV : exactement deux colonnes, temps (s) puis puissance (W ou kW).')
    # Ordre documenté ; les en-têtes sont requis pour éviter de perdre le premier point.
    noms=[str(c).strip().lower() for c in df.columns]
    if noms[0] not in ('t','temps','temps_s','time','time_s','t_s') or noms[1] not in ('p','puissance','puissance_w','puissance_kw','power','power_w','power_kw','p_w','p_kw'):
        raise ValueError('En-têtes attendus : t,P (ou temps_s,puissance_W).')
    if noms[1].endswith('_kw') and unite!='kW' or noms[1].endswith('_w') and unite!='W':
        raise ValueError('Unité de puissance choisie incompatible avec l’en-tête du CSV.')
    t=pd.to_numeric(df.iloc[:,0],errors='raise').to_numpy(dtype=float)
    P=pd.to_numeric(df.iloc[:,1],errors='raise').to_numpy(dtype=float)*(1000 if unite=='kW' else 1)
    return verifier_profil(t,P)


def verifier_profil(t,P):
    t=np.asarray(t,dtype=float); P=np.asarray(P,dtype=float)
    if t.ndim!=1 or P.shape!=t.shape or len(t)<2 or not np.all(np.isfinite(t)) or not np.all(np.isfinite(P)) or t[0]!=0 or np.any(np.diff(t)<=0) or np.any(P<0):
        raise ValueError('Le temps doit partir de 0, être strictement croissant ; puissances finies et positives ou nulles.')
    return t,P


def verifier_configuration(cfg):
    p=verifier_parametres(cfg['parametres'])
    N=float(cfg['nombre_chaines']); Pn=float(cfg['puissance_nominale_pac_W']); tol=float(cfg['tolerance_energie_propulsive'])
    if not np.isfinite(N) or N<1 or N!=int(N): raise ValueError('Nombre de chaînes identiques : entier positif.')
    if not np.isfinite(Pn) or Pn<=0: raise ValueError('Puissance nominale de PAC par chaîne, en W, indispensable pour le débit d’H₂.')
    if not np.isfinite(tol) or not 0<tol<=1: raise ValueError('Tolérance énergétique dans ]0,1].')
    if cfg['mode'] not in ('long_trajet','transitoire'): raise ValueError('Mode invalide.')
    for k in ('pas_max_reduit','pas_profil'):
        x=cfg.get(k)
        if x is None and k=='pas_profil': continue
        if not np.isfinite(x) or x<=0: raise ValueError(k+' : pas strictement positif et fini.')
    eta=float(cfg.get('rendement_recharge_quai',1.))
    if not np.isfinite(eta) or not 0<eta<=1: raise ValueError('Rendement recharge à quai : dans ]0,1].')
    return p,int(N),Pn,tol


def capacite_batterie_nominale_kwh(p):
    # Intégrale de U_oc(s) * Q_Ah ds pour s dans [0,1], en Wh.
    return p['Q_Ah']*(p['kappa_1']+0.5*p['kappa_2'])/1000


def bilan_navire(t, p_arbre, cfg):
    """Simule la demande mécanique totale répartie sur N chaînes identiques.
    Retourne les énergies réelles, capacités installées et consommation H₂.
    Le modèle MATLAB ne calcule pas directement la masse H₂.
    """
    p,N,Pn,tol=verifier_configuration(cfg)
    t=np.asarray(t,dtype=float); t=t-t[0]; p_arbre=np.asarray(p_arbre,dtype=float)
    t,P=verifier_profil(t,p_arbre/N)
    if not np.any(P>0): raise ValueError('Demande propulsive nulle.')
    resume,r=calculer(t,P,p,mode=cfg['mode'],pas_profil=cfg.get('pas_profil'),pas_max_reduit=cfg['pas_max_reduit'],dossier_matlab=cfg.get('dossier_matlab'),details=True)
    if not r['SoC_valide']: raise ValueError('MATLAB : état de charge hors limites ; redimensionner la batterie.')
    soc,part_pac,part_bat=map(float,resume)
    if not all(np.isfinite([soc,part_pac,part_bat,r['E_totale'],r['E_prop'],r['E_prop_consigne'],r['P_pac_max']])) or r['E_totale']<=0 or r['E_prop_consigne']<=0:
        raise ValueError('MATLAB : bilan incomplet, non fini ou énergie totale non positive.')
    if abs(r['E_prop']-r['E_prop_consigne'])/r['E_prop_consigne']>tol:
        raise ValueError('MATLAB : écart énergie propulsive réelle/consigne trop élevé ; vérifier moteur, nombre de chaînes et commande.')
    if not np.isfinite(r['erreur_relative']) or r['erreur_relative']>100*tol:
        raise ValueError('MATLAB : erreur RMS relative de suivi de vitesse trop élevée.')
    for cle in ('E_pac','E_bat_decharge','E_bat_charge'):
        if not np.isfinite(r[cle]) or r[cle]<0: raise ValueError('Énergie MATLAB invalide : '+cle)
    if r['P_pac_max']>Pn*(1+1e-6): raise ValueError('Puissance PAC réelle supérieure à la puissance nominale déclarée : redimensionner.')
    Ppac=np.asarray(r['P_pac'],dtype=float); tp=np.asarray(r['t_P_pac'],dtype=float)
    Pbat=np.asarray(r['P_bat'],dtype=float); tb=np.asarray(r['t_P_bat'],dtype=float)
    for name,x,tx in [('PAC',Ppac,tp),('batterie',Pbat,tb)]:
        if x.ndim!=1 or x.shape!=tx.shape or len(tx)<2 or np.any(np.diff(tx)<0) or not np.all(np.isfinite(x)) or not np.all(np.isfinite(tx)) or not np.isclose(tx[0],0,atol=1e-6) or not np.isclose(tx[-1],t[-1],rtol=0,atol=1e-6):
            raise ValueError('Signal '+name+' incomplet ou invalide.')
    if np.min(Ppac)<-max(1e-6,Pn*1e-6): raise ValueError('Puissance PAC négative incompatible avec le calcul de consommation.')
    masse=N*hydrogene(tp,np.maximum(Ppac,0),Pn)[2]
    # Rétablissement du SoC initial à quai, chargeur idéal (hors pertes de recharge).
    s0=float(r['SoC_initial']); sf=float(r['SoC_final'])
    if not np.isfinite(s0) or not np.isfinite(sf): raise ValueError('SoC non fini.')
    delta_chim=N*p['Q_Ah']*(p['kappa_1']*(s0-sf)+0.5*p['kappa_2']*(s0*s0-sf*sf))/1000
    eta_quai=float(cfg.get('rendement_recharge_quai',1.))
    e_stock=max(0.,delta_chim)
    e_quai=e_stock/eta_quai
    total=N*r['E_totale']/3.6e6
    bilan={'source':'MATLAB / Stan','mode':cfg['mode'],'tau_pac_s':p['tau_pac'],'nombre_chaines':N,
           'energie_bus_kwh':total,'energie_pile_kwh':N*r['E_pac']/3.6e6,
           'energie_batterie_decharge_kwh':N*r['E_bat_decharge']/3.6e6,
           'energie_batterie_charge_kwh':N*r['E_bat_charge']/3.6e6,
           'energie_batterie_nette_kwh':N*r['E_bat_net']/3.6e6,
           'energie_quai_trajet_kwh':e_quai,'energie_batterie_a_restituer_kwh':e_stock,
           'rendement_recharge_quai':eta_quai,'pertes_recharge_quai_kwh':e_quai-e_stock,'soc_initial':s0,'soc_final':soc/100,
           'part_pile_nette':part_pac/100,'part_batterie_nette':part_bat/100,
           'masse_H2_kg':masse,'energie_propulsive_reelle_kwh':N*r['E_prop']/3.6e6,
           'energie_propulsive_demandee_kwh':N*r['E_prop_consigne']/3.6e6,
           'puissance_pile_max_kW':N*r['P_pac_max']/1000,
           'puissance_batterie_decharge_max_kW':N*r['P_bat_decharge_max']/1000,
           'puissance_batterie_charge_max_kW':N*r['P_bat_charge_max']/1000,
           'erreur_RMS_relative_pct':r['erreur_relative'],'temps_simulink_s':r['temps_simulink'],
           'capacite_nominale_batterie_kwh':N*capacite_batterie_nominale_kwh(p),
           'puissance_nominale_pac_kW':N*Pn/1000,'surplus_soc_non_credite_kwh':max(0.,-delta_chim)}
    # Pics électriques estimés à partir des signaux à leurs instants enregistrés.
    tu=np.union1d(tp,tb); bus=N*(np.interp(tu,tp,Ppac)+np.interp(tu,tb,Pbat))
    warnings=['MATLAB : chaînes identiques et partage uniforme ; capacité batterie installée nominale (marge historique non appliquée).',
              'P_pac MATLAB est brute : consommation H₂ estimée avec la loi historique pile + compresseur (nette), approximation à valider ; aucun rendement moteur externe ajouté. Recharge à quai jusqu’au SoC initial, rendement de recharge paramétrable ; hors ACV de la recharge.']
    if delta_chim<0: warnings.append('SoC final supérieur à l’initial : surplus stocké non crédité ; cycle répété à SoC initial imposé.')
    if any(not np.isfinite(p[k]) for k in ('I_pac_lim','I_bat_decharge_lim','I_bat_charge_lim')): warnings.append('Limites de courant constructeur non renseignées : dimensionnement électrique non validé.')
    if cfg['mode']=='transitoire': warnings.append('Limites de courant du modèle réduit non garanties en transitoire : vérifier les saturations Simulink.')
    return dict(p_tot=N*(np.interp(t,tp,Ppac)+np.interp(t,tb,Pbat)),p_pile=N*Ppac,
                p_arbre=p_arbre,batterie_wh=1000*bilan['capacite_nominale_batterie_kwh'],masse_h=masse,
                energie_pile_j=N*r['E_pac'],bilan_pile_batterie=bilan,
                puissance_pile_nom_W=N*Pn,puissance_moteur_nom_W=N*p['C_n']*p['Omega_n'],
                energie_bus_j=N*r['E_totale'],puissance_bus_max_W=float(max(bus)),
                energie_propulsive_j=N*r['E_prop'],nombre_moteurs=N,avertissements=warnings)
