from dataclasses import dataclass
from typing import Dict, Any
from utils.path_utils import get_default_playlist_dir

MIN_WINDOW_WIDTH = 850
MIN_WINDOW_HEIGHT = 600

PERSISTED_FIELDS = (
    "lambda_mmr",
    "vlc_custom_path",
    "export_folder_path",
    "theme_mode",
    "window_width",
    "window_height",
)


@dataclass
class SessionState:
    """
    Entité représentant l'état persistant d'une session utilisateur AIC.
    """

    active_nav_index: int = 0
    search_query: str = ""
    filter_liked_only: bool = False
    lambda_mmr: float = 0.7
    vlc_custom_path: str = ""
    export_folder_path: str = ""
    last_generated_playlist_path: str = ""
    theme_mode: str = "system"  # "system", "dark" ou "light"
    window_width: int = 1100
    window_height: int = 750

    def get_effective_export_folder(self) -> str:
        """Retourne le dossier d'export configuré ou le dossier par défaut de l'OS."""
        if self.export_folder_path:
            return self.export_folder_path
        return str(get_default_playlist_dir())

    def to_dict(self) -> Dict[str, Any]:
        """Réglages à conserver entre deux lancements (hors recherche, filtre et navigation)."""
        return {name: getattr(self, name) for name in PERSISTED_FIELDS}

    def restore(self, data: Dict[str, Any]) -> None:
        """Applique des réglages sauvegardés en ignorant les valeurs absentes ou invalides."""
        for name in PERSISTED_FIELDS:
            value = data.get(name)
            current = getattr(self, name)
            if isinstance(current, float) and type(value) is int:
                value = float(value)
            if type(value) is type(current):
                setattr(self, name, value)

        self.lambda_mmr = min(1.0, max(0.0, self.lambda_mmr))
        self.window_width = max(MIN_WINDOW_WIDTH, self.window_width)
        self.window_height = max(MIN_WINDOW_HEIGHT, self.window_height)
        if self.theme_mode not in ("system", "light", "dark"):
            self.theme_mode = "system"
