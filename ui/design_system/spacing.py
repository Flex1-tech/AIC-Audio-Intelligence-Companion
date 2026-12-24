"""
Design Tokens - Espacements, Marges et Rayons de Bordure pour AIC.
"""


class Spacing:
    XS = 4
    SM = 8
    MD = 12
    LG = 16
    XL = 24
    XXL = 32


class Radii:
    BUTTON = 8
    SM = 6  # Petits boutons, chips
    MD = 10  # Cartes d'items, champs de saisie
    LG = 14  # Zone d'import, grands conteneurs
    FULL = 9999  # Pills et boutons ronds
