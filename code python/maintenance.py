"""Coefficients de maintenance provisoires : données et régressions documentées.
Tous les intervalles sont calendaires (années), conformément à la V8.
"""
from math import isfinite


def regression_origine(points):
    if len(points)<2 or any(x<=0 or y<0 for x,y in points):
        raise ValueError('Au moins deux observations positives requises.')
    return sum(x*y for x,y in points)/sum(x*x for x,y in points)


def regression_affine(points):
    if len(points)<2: raise ValueError('Deux observations minimum.')
    x=sum(p[0] for p in points)/len(points); y=sum(p[1] for p in points)/len(points)
    den=sum((a-x)**2 for a,b in points)
    if den<=0: raise ValueError('Dimensions identiques.')
    b=sum((a-x)*(v-y) for a,v in points)/den
    return y-b*x,b


def cout_intervention(ligne, capacite, prix, fixe=0.):
    if not all(isfinite(x) and x>=0 for x in (capacite,prix,fixe)):
        raise ValueError('Coûts et capacité de maintenance non négatifs requis.')
    if ligne == 'coque de bateau':
        return 0.
    if ligne.startswith('Moteur'):
        return fixe+prix*capacite
    return prix


def cout_annuel_maintenance(cout, intervalle):
    if cout==0 and intervalle==0: return 0.
    if not isfinite(intervalle) or intervalle<=0:
        raise ValueError('Intervalle de maintenance strictement positif (années).')
    return cout/intervalle
