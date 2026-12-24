from __future__ import annotations

import threading
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    import onnxruntime as ort
    import numpy as np


class MusicnnProvider:
    """
    Fournisseur d'inférence audio Deep Learning MusiCNN (ONNX Runtime).
    """

    def __init__(self, model_path: str = "msd-musicnn-1.onnx"):
        self.model_path = model_path
        self._session: Optional[ort.InferenceSession] = None
        self._lock = threading.Lock()

    def get_session(self) -> ort.InferenceSession:
        if self._session is None:
            with self._lock:
                if self._session is None:
                    from extraction import load_musicnn

                    self._session = load_musicnn(self.model_path)
        return self._session

    def is_model_loaded(self) -> bool:
        return self._session is not None

    def extract_embedding(self, file_path: str) -> Optional[np.ndarray]:
        from extraction import compute_embedding

        session = self.get_session()
        return compute_embedding(file_path, session)


# Instance partagée par tous les services : le modèle n'est chargé qu'une fois.
musicnn_provider = MusicnnProvider()
