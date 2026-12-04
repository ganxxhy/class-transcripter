import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agente"))
from estudio.infrastructure.audio.dual_audio import Mixer, RATE, MAX_BUFFER


class DualAudioTests(unittest.TestCase):
    def test_mix_uses_one_sample_clock(self):
        chunks = []
        mixer = Mixer(lambda rate, data: chunks.append((rate, data)))
        mixer.feed_microphone(48000, np.full(4800, .2, dtype=np.float32))
        mixer.feed_system(48000, np.full(1200, .3, dtype=np.float32))
        self.assertEqual(chunks[0][0], RATE)
        self.assertEqual(len(chunks[0][1]), 400)
        np.testing.assert_allclose(chunks[0][1], .5)

    def test_jitter_reserve_preserves_output_clock(self):
        chunks = []
        mixer = Mixer(lambda rate, data: chunks.append(data))
        mixer.feed_microphone(RATE, np.full(400, .2, dtype=np.float32))
        mixer.feed_system(RATE, np.full(400, .3, dtype=np.float32))
        np.testing.assert_allclose(chunks[0], .3)
        mixer.feed_microphone(RATE, np.full(1200, .2, dtype=np.float32))
        mixer.feed_system(RATE, np.full(400, .3, dtype=np.float32))
        np.testing.assert_allclose(chunks[1], .5)
        self.assertEqual(sum(map(len, chunks)), 800)

    def test_missing_microphone_does_not_duplicate_duration(self):
        chunks = []
        mixer = Mixer(lambda rate, data: chunks.append(data))
        mixer.feed_system(RATE, np.ones(400, dtype=np.float32))
        np.testing.assert_array_equal(chunks[0], np.ones(400))

    def test_buffer_is_bounded_and_mix_is_clipped(self):
        chunks = []
        mixer = Mixer(lambda rate, data: chunks.append(data))
        mixer.feed_microphone(RATE, np.ones(MAX_BUFFER * 2, dtype=np.float32))
        self.assertEqual(len(mixer.pending), MAX_BUFFER)
        mixer.feed_system(RATE, np.ones(400, dtype=np.float32))
        np.testing.assert_array_equal(chunks[0], np.ones(400))


if __name__ == "__main__":
    unittest.main()
