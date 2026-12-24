"""
Couleurs d'AIC, tirées du logo : la structure du A en cyan, l'onde sonore en orange.

Une couleur, un rôle :
- Orange : la musique. Le bouton principal, les likes et l'analyse en cours.
- Cyan   : l'interface. Navigation, sélection, champs actifs, curseurs et liens.
- Vert et rouge : seulement pour dire qu'un état est bon ou qu'il y a une erreur.

Les composants n'utilisent pas ces valeurs directement mais les rôles du thème (ft.Colors.*, voir
theme.py), qui changent entre le mode clair et le mode sombre. Exceptions : ce qui est identique
dans les deux modes (boutons pleins, écran de démarrage).
"""


class ObsidianColors:
    # ── Couleurs du logo, identiques en clair et en sombre ────────────────────
    ORANGE = "#FE8F40"
    ORANGE_HOVER = "#FFA05C"
    ON_ORANGE = "#0F1117"  # 8,4:1 sur l'orange
    CYAN = "#30C4EF"

    # ── Mode sombre ───────────────────────────────────────────────────────────
    BG_DARK = "#0F1117"  # Fond de l'application
    SURFACE_DARK = "#161922"  # Barres, cartes, dialogues
    SURFACE_ELEVATED = "#1E2330"  # Badges, boutons désactivés
    BORDER_DARK = "#2A3042"
    CYAN_CONTAINER = "#0B2F3B"  # Élément sélectionné
    ORANGE_CONTAINER = "#3E2412"
    SUCCESS = "#10B981"
    SUCCESS_CONTAINER = "#064E3B"
    ERROR = "#F87171"
    TEXT_PRIMARY = "#F9FAFB"
    TEXT_SECONDARY = "#9CA3AF"

    # ── Mode clair : versions foncées, lisibles sur fond blanc ────────────────
    LIGHT_BG = "#F6F7F9"
    LIGHT_SURFACE = "#FFFFFF"
    LIGHT_SURFACE_ELEVATED = "#EDEFF3"
    LIGHT_BORDER = "#C9CFD9"
    LIGHT_CYAN = "#0A7396"
    LIGHT_CYAN_CONTAINER = "#D5F0F9"
    LIGHT_ORANGE = "#B04A08"
    LIGHT_ORANGE_CONTAINER = "#FFE3CE"
    LIGHT_SUCCESS = "#047857"
    LIGHT_SUCCESS_CONTAINER = "#BBF7D0"
    LIGHT_ERROR = "#B91C1C"
    LIGHT_TEXT_PRIMARY = "#14171F"
    LIGHT_TEXT_SECONDARY = "#566070"

    # ── Messages et actions irréversibles, identiques dans les deux modes ─────
    ERROR_BG = "#B91C1C"
    ERROR_HOVER = "#991B1B"
    TEXT_WHITE = "#FFFFFF"
    TEXT_MUTED = "#8B93A1"  # Sous-titre de l'écran de démarrage
