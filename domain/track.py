from dataclasses import dataclass
from typing import Optional
from pathlib import Path


@dataclass
class Track:
    """
    Entité du Domaine représentant une piste audio dans AIC.
    Contient les métadonnées de la piste, son hash BLAKE3 et son état d'interaction.
    """

    file_path: str
    file_name: str = ""
    file_hash: Optional[str] = None
    file_size_bytes: int = 0
    duration_seconds: float = 0.0
    audio_format: str = ""
    is_liked: bool = False
    is_valid: bool = True
    in_database: bool = False
    mmr_score: Optional[float] = None

    def __post_init__(self):
        if not self.file_name and self.file_path:
            p = Path(self.file_path)
            self.file_name = p.name
            if not self.audio_format:
                self.audio_format = p.suffix.lstrip(".").upper()

    @property
    def title(self) -> str:
        """Nom du fichier sans son extension."""
        return Path(self.file_name).stem

    @property
    def formatted_size(self) -> str:
        """Taille du fichier (ex : 850 Ko, 8,5 Mo, 74 Mo)."""
        size = max(0, self.file_size_bytes) / 1024
        for unit in ("Ko", "Mo", "Go"):
            if size < 1024 or unit == "Go":
                break
            size /= 1024
        decimals = 1 if size < 10 and unit != "Ko" else 0
        return f"{size:.{decimals}f} {unit}".replace(".", ",")
