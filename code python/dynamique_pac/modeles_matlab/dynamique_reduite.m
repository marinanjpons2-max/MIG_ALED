function [dx, y] = dynamique_reduite(x, omega_ref, C_ff, p)
% Modele moyen quasi-stationnaire, moteur DC et boost ideaux.
% x = [Omega; I_pac; SoC; z_PI; E_pac; E_decharge; E_charge;
%      E_prop; integrale_abs_erreur; integrale_erreur_carree;
%      E_frottement; E_joule_m; E_joule_bat]
% Les 9 derniers etats sont des compteurs, non des dynamiques physiques.
% p: ordre defini dans construire_modele_reduit.m
J=p(1); f=p(2); kQ=p(3); k=p(4); Rm=p(5); Cmax=p(6);
Kp=p(7); Ki=p(8); tau=p(9); E0=p(10); Rd=p(11);
k1=p(12); k2=p(13); R0=p(14); Q=p(15);
smin=p(16); smax=p(17); Ipmax=p(18); Ibdis=p(19);
Ibchg=p(20); aw=p(21); Taw=p(22);

Omega=x(1); s=x(3); z=x(4);
% Protection des evaluations intermediaires du solveur (pas de clipping SoC).
w=max(Omega,0);
Ip_lim=min(Ipmax,E0/(2*Rd));
Ip=min(max(x(2),0),Ip_lim);
Up=E0-Rd*Ip; Pp=Up*Ip;
Uoc=k1+k2*s;
statut=0;
if Uoc<=0
    statut=2;
end
Uoc=max(Uoc,1e-6); % protection numerique seulement; statut invalide ci-dessus

% 1. PI vitesse, anticipation et limites de courant/couple/tension.
e=omega_ref-Omega;
Cdem=C_ff+Kp*e+z;
Imax=Cmax/k;
Em=k*w;
% Hacheur moteur unipolaire: 0 <= Um <= Ubus.
Ilo=max(-Imax,-Em/Rm);
% Branche batterie haute tension; borne mathematique, pas une valeur nominale.
Idis=min(Ibdis,(1-1e-8)*Uoc/(2*R0));
Pbmax=(Uoc-R0*Idis)*Idis;
Pmax=Pp+Pbmax;
% Limite superieure de courant par puissance disponible (branche traction).
D=Em^2+4*Rm*Pmax;
if Em+sqrt(D)>0
    Ipow=2*Pmax/(Em+sqrt(D));
else
    Ipow=0;
end
% Tension de bus a alpha_m=1, obtenue par bilan exact de puissance.
A=1/R0+1/Rm; B=Uoc/R0+Em/Rm;
Vfull=(B+sqrt(B^2+4*A*Pp))/(2*A);
Ivolt=(max(Uoc/2,Vfull)-Em)/Rm;
Ihi=min(Imax,min(Ipow,Ivolt));
if Ihi<Ilo-1e-8
    statut=3; % aucune solution couple/tension/puissance
end
Im=max(Ilo,min(Cdem/k,Ihi));
Cm=k*Im; Um=Em+Rm*Im; Pm=Um*Im;

% 2. Bilan du bus sans stockage ni pertes des convertisseurs.
Pb=Pm-Pp;
Db=Uoc^2-4*R0*Pb;
if Db<0
    statut=2;
end
% Racine stable numeriquement, branche haute tension.
Ib=2*Pb/(Uoc+sqrt(max(Db,0)));
Ub=Uoc-R0*Ib;
alpha=Um/max(Ub,1e-9);
duty=1-Up/max(Ub,1e-9);
if Ib>Idis+1e-6 || Ib < -Ibchg-1e-6 || Ub<=0
    statut=2;
end
if alpha < -1e-7 || alpha>1+1e-7 || abs(Im)>Imax+1e-6
    statut=3;
end
% Boost d'origine: 0.05 <= duty <= 0.9. Hors domaine: arret, pas de
% transfert ideal fictif. Le test s'applique meme a courant nul: la
% structure d'origine ne modelise pas de contacteur d'isolement.
if duty<0.05-1e-7 || duty>0.9+1e-7
    statut=4;
end
if s<smin-1e-7 || s>smax+1e-7
    statut=1;
end
if Omega < -1e-5 || x(2)<-1e-5*max(Ip_lim,1) || x(2)>Ip_lim+1e-5*max(Ip_lim,1)
    statut=5;
end

% 3. Gestion energetique IDENTIQUE au bloc f_ff du modele d'origine:
% P_ref=max(P_m,0), inverse de la courbe ohmique, filtre de courant.
Pref=min(max(Pm,0),(E0-Rd*Ip_lim)*Ip_lim);
Dp=max(E0^2-4*Rd*Pref,0);
Iref=2*Pref/(E0+sqrt(Dp));
% 4. Dynamique mecanique et integrateur du PI (anti-windup optionnel).
dw=(Cm-f*Omega-kQ*Omega*abs(Omega))/J;
dIp=(Iref-x(2))/tau;
ds=-Ib/(3600*Q);
dz=Ki*e;
if aw>0.5
    dz=dz+(Cm-Cdem)/Taw;
end
Pprop=kQ*w^3;
dx=[dw;dIp;ds;dz;Pp;max(Pb,0);max(-Pb,0);Pprop;abs(e);e^2;f*w^2;Rm*Im^2;R0*Ib^2];
% Sorties, dans l'ordre exact du Demux.
y=[Pp;Up;Ip;Pb;Ub;Ib;s;omega_ref;Omega;Im;Um;Pm;Cm;Cdem;alpha;statut;Pprop;duty];
end
