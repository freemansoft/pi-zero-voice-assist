# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
import array
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import volume  # noqa: E402

LOUD = array.array("h", [0, 1000, -1000, 20000, 32767, -32768])


class VolumeTest(unittest.TestCase):
    def at(self, percent):
        with tempfile.TemporaryDirectory() as folder:
            level = volume.Volume(Path(folder) / "volume")
            level.set(percent)
        return list(array.array("h", level.apply(LOUD.tobytes())))

    def test_unchanged_leaves_audio_alone(self):
        self.assertEqual(self.at(volume.UNCHANGED), list(LOUD))

    def test_normal_is_a_quarter_of_that(self):
        self.assertEqual(self.at(volume.NORMAL)[1:3], [251, -251])

    def test_quieter(self):
        self.assertEqual(self.at(55)[1:3], [501, -501])

    def test_loudest_doubles_quiet_parts_without_overflow(self):
        result = self.at(100)
        self.assertEqual(result[1:3], [1995, -1995])
        self.assertTrue(20000 < result[3] < result[4] <= 32767 and result[5] >= -32768, result)

    def test_missing_or_damaged_file_gives_normal(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "volume"
            self.assertEqual(volume.Volume(file).percent, volume.NORMAL)
            file.write_text("loud")
            self.assertEqual(volume.Volume(file).percent, volume.NORMAL)


if __name__ == "__main__":
    unittest.main()
