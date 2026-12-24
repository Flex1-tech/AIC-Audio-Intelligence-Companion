import math
from typing import List

import flet as ft
from domain.track import Track
from ui.components.track_item import TrackItem
from ui.design_system.spacing import Spacing


class TrackList(ft.Column):
    """
    Liste défilante de morceaux, rapide quelle que soit la taille de la bibliothèque.

    Seules les lignes proches de l'écran existent. Pendant le défilement, celles qui en sortent
    sont replacées de l'autre côté avec un nouveau morceau : le morceau n° i occupe toujours
    la ligne i % (nombre de lignes), donc les lignes encore visibles ne changent pas.
    """

    ROW_PITCH = TrackItem.HEIGHT + Spacing.SM
    BUFFER = 10  # Lignes d'avance au-dessus et en dessous de l'écran

    def __init__(self, empty_state: ft.Control, **row_callbacks):
        self._row_callbacks = row_callbacks
        self._empty_state = empty_state
        self._tracks: List[Track] = []
        self._rows: List[TrackItem] = []
        self._first = 0
        self._offset = 0.0
        self._viewport = 800.0  # Corrigé dès que la taille réelle est connue
        self._stack = ft.Stack()

        super().__init__(
            controls=[self._stack],
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            scroll_interval=30,
            on_scroll=self._handle_scroll,
            on_size_change=self._handle_size_change,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def set_tracks(self, tracks: List[Track], show_empty_state: bool = False, from_top: bool = False) -> None:
        """Remplace les morceaux affichés, en gardant la position sauf si from_top. L'appelant déclenche update()."""
        self._tracks = tracks
        if from_top:
            self._offset = 0.0
        if show_empty_state:
            self.controls = [self._empty_state]
            return
        self.controls = [self._stack]
        self._stack.height = max(0, len(tracks) * self.ROW_PITCH - Spacing.SM)
        self._offset = min(self._offset, max(0.0, self._stack.height - self._viewport))
        self._place_rows()

    def _place_rows(self) -> None:
        count = min(len(self._tracks), math.ceil(self._viewport / self.ROW_PITCH) + 2 * self.BUFFER)
        self._first = max(0, min(int(self._offset // self.ROW_PITCH) - self.BUFFER, len(self._tracks) - count))
        while len(self._rows) < count:
            row = TrackItem(self._tracks[0], **self._row_callbacks)
            row.left = row.right = 0
            self._rows.append(row)
        for index in range(self._first, self._first + count):
            row = self._rows[index % count]
            row.bind(self._tracks[index])
            row.top = index * self.ROW_PITCH
        self._stack.controls = self._rows[:count]

    def _move_to(self, offset: float) -> None:
        """Replace les lignes seulement quand le bord de la réserve approche."""
        self._offset = max(0.0, offset)
        last_start = len(self._tracks) - len(self._stack.controls)
        first = max(0, min(int(self._offset // self.ROW_PITCH) - self.BUFFER, last_start))
        # Au début et à la fin de la liste, il n'y a plus de lignes d'avance : toujours s'aligner.
        at_edge = first in (0, last_start)
        if first == self._first or (not at_edge and abs(first - self._first) < self.BUFFER // 2):
            return
        self._place_rows()
        try:
            self._stack.update()
        except RuntimeError:
            pass

    def _handle_scroll(self, e: ft.OnScrollEvent) -> None:
        self._move_to(e.pixels)

    def _handle_size_change(self, e) -> None:
        if e.height and e.height != self._viewport:
            self._viewport = e.height
            if self._tracks:
                self._place_rows()
                self._stack.update()
