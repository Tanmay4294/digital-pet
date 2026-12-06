import numpy as np

from app.integrations import loopback_audio_level


def test_loopback_audio_level_reduces_samples_to_normalized_rms():
    assert loopback_audio_level(np.zeros((256, 2), dtype=np.float32)) == 0.0
    quiet = loopback_audio_level(np.full((256, 2), 0.05, dtype=np.float32))
    loud = loopback_audio_level(np.full((256, 2), 0.25, dtype=np.float32))
    assert 0.0 < quiet < loud <= 1.0
    assert loopback_audio_level(np.ones((256, 2), dtype=np.float32)) == 1.0
