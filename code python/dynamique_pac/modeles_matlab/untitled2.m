% Donnees du systeme
%Choix de commande
    Omega_sat = Omega_n*epsilon   %Erreur de vitesse max autorisée avant saturation
    T_r = 1.5*T_s;    % Mesure en milieu de periode + MAJ a la prochaine
%Constantes du PI DC
    T_i= L/R_d          % Constante de temps du PI (compensation de pôle)
    K_p = L*w_c*sqrt(1+(tau_filtre*w_c)^2)  %Gain du PI normalisé (sans dépendance en U_bus)
%Constantes moteur et système 
    k_Q = C_n/(Omega_n^2)      %Coefficient de charge
    C_dispo = C_max-C_n  %Couple disponible en régime étbali
%Réglage PI courant
    T_ic = L_m/R_m      %Constante de temps du PI de courant moteur (compensation de pôle)
    K_pc = L_m*w_cc*sqrt(1+(tau_filtre*w_cc)^2)     %Gain proportionnel du PI de courant
%Réglage PI vitesse
    
    Ti_Om = J/f         %Réglage temps PI de vitesse par compensation de pôle
    %Choix de la pulsation de coupure
        wc_Om1 = w_cc/10    %Pour assurer que la boucle de courant est plus rapide et assurer un "1er ordre du pt de vue de la vitesse
        wc_max = min(wc_Om1,wc_Om2)     %Plafond de bande passante
        wc_Om3 = C_dispo/(J*Omega_sat)      %Coupur imposée par la saturation en couple pour rester linéaire
        wc_Om = min(wc_max,wc_Om3)
    
    Kp_Om = J*wc_Om*sqrt((1+(wc_Om/w_cc)^2)*(1+(wc_Om*tau_filtre)^2))     %Calcul du gain proportionnel    


    
