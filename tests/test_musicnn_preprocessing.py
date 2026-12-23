"""
tests/test_musicnn_preprocessing.py
-----------------------------------
Garantit que l'entrée de MusiCNN est conforme à celle de son entraînement, et que des
embeddings calculés avec un ancien prétraitement ne sont jamais réutilisés.
"""

import numpy as np
import pytest

import extraction

SR = 16000


def _tone(freq: float, seconds: float = 10.0) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return (0.14 * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def _row(i: int, value: float = 1.0) -> dict:
    return {
        "file_hash": f"hash{i}",
        "file_name": f"{i}.mp3",
        "file_path": f"/old/{i}.mp3",
        "file_size_bytes": 1,
        "taggram": np.zeros(50, dtype=np.float32),
        "vector": np.full(200, value, dtype=np.float32),
    }


def test_batch_matches_reference_musicnn_formula():
    """Référence : jordipons/musicnn, extractor.py — log10(10000 * mel + 1)."""
    import librosa

    audio = _tone(440)
    batch = extraction.audio_to_musicnn_batch(audio)
    mel = librosa.feature.melspectrogram(y=audio, sr=SR, n_fft=512, hop_length=256, n_mels=96)
    expected = np.log10(10000 * mel + 1).T

    assert batch.shape[1:] == (187, 96)
    np.testing.assert_allclose(batch[0], expected[:187], rtol=1e-4, atol=1e-4)


def test_loud_audio_is_not_clipped():
    """L'ancien prétraitement plafonnait à 1.0 et perdait la dynamique des passages forts."""
    quiet, loud = _tone(440) * 0.5, _tone(440) * 5
    peak_quiet = extraction.audio_to_musicnn_batch(quiet).max()
    peak_loud = extraction.audio_to_musicnn_batch(loud).max()

    # ×10 en amplitude = ×100 en puissance = +2 en log10
    assert peak_loud - peak_quiet == pytest.approx(2.0, abs=0.01)


def test_silence_and_short_audio():
    batch = extraction.audio_to_musicnn_batch(np.zeros(SR, dtype=np.float32))
    assert batch.shape == (1, 187, 96)
    assert np.all(batch == 0.0)


def test_old_embeddings_are_kept_but_ignored(tmp_path):
    import lancedb
    from schema import TrackEmbeddingModel

    db = lancedb.connect(str(tmp_path))
    db.create_table("audio_embeddings", schema=TrackEmbeddingModel).add([_row(0), _row(1)])

    table = extraction.initialize_database(str(tmp_path))

    assert table.count_rows() == 0
    assert extraction.get_existing_embeddings(["hash0", "hash1"], table) == {}
    assert db.open_table("audio_embeddings").count_rows() == 2


def test_database_reopens_with_its_rows(tmp_path):
    extraction.initialize_database(str(tmp_path)).add([_row(0)])
    assert extraction.initialize_database(str(tmp_path)).count_rows() == 1


def test_interrupted_analysis_keeps_finished_batches(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, "INSERT_BATCH_SIZE", 2)
    paths = []
    for i in range(5):
        f = tmp_path / f"{i}.mp3"
        f.write_bytes(bytes([i]) * 64)
        paths.append(str(f))

    def fake_embedding(path, _session):
        if path == paths[4]:
            raise RuntimeError("interruption")
        return np.ones(200, dtype=np.float32), np.zeros(50, dtype=np.float32)

    monkeypatch.setattr(extraction, "compute_embedding", fake_embedding)
    table = extraction.initialize_database(str(tmp_path / "db"))

    with pytest.raises(RuntimeError):
        extraction.process_files_batch(dict.fromkeys(paths, False), None, table)
    assert table.count_rows() == 4

    # La reprise ne recalcule que le morceau manquant et rend tous les vecteurs.
    calls = []
    monkeypatch.setattr(
        extraction,
        "compute_embedding",
        lambda p, _s: calls.append(p) or (np.ones(200, dtype=np.float32), np.zeros(50, dtype=np.float32)),
    )
    vectors = extraction.process_files_batch(dict.fromkeys(paths, False), None, table)
    assert calls == [paths[4]]
    assert set(vectors) == set(paths)
    assert table.count_rows() == 5
