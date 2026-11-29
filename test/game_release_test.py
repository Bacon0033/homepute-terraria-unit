import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import game_release


class GameReleaseTests(unittest.TestCase):
    def test_latest_selects_the_official_pc_archive(self):
        with patch.object(game_release, "official_download",
                          return_value=io.BytesIO(b'["terraria-server-1461.zip","terraria-server-1458.zip"]')):
            self.assertEqual(game_release.resolve_release("latest"), "1461")

    def test_unavailable_feed_never_launches_an_unverified_cached_build(self):
        with patch.object(game_release, "official_download", side_effect=OSError("offline")) as request, \
             patch.object(game_release.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "verify the latest"):
                game_release.game_directory("LATEST")
            self.assertEqual(request.call_count, 3)

    def test_transient_failure_uses_the_newly_verified_build(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(Path, "home", return_value=Path(directory)), \
             patch.object(game_release, "resolve_release", side_effect=[OSError("offline"), "1461"]), \
             patch.object(game_release.time, "sleep"), patch.object(Path, "write_text"):
            cached = Path(directory) / "game-1461"
            cached.mkdir()
            (cached / "TerrariaServer.exe").touch()
            self.assertEqual(game_release.game_directory("LATEST"), (cached, "1461"))

    def test_installed_exact_version_can_start_offline(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(Path, "home", return_value=Path(directory)), \
             patch.object(game_release, "official_download", side_effect=AssertionError("unexpected lookup")):
            cached = Path(directory) / "game-1461"
            cached.mkdir()
            (cached / "TerrariaServer.exe").touch()
            self.assertEqual(game_release.game_directory("1.4.6.1"), (cached, "1461"))
