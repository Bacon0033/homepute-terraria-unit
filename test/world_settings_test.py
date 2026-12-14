from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from world_settings import announcement_args, world_config


class WorldSettingsTests(unittest.TestCase):
    def test_plain_seed_and_evil_use_selected_world_options(self):
        config = world_config({"TERRARIA_SEED": "island", "TERRARIA_EVIL": "2"}, 3, "2")
        self.assertIn("seed=3.3.2.island", config)
        self.assertIn("difficulty=2", config)

    def test_full_seed_keeps_generation_choices_unless_overridden(self):
        env = {"TERRARIA_SEED": "1.2.1.island"}
        self.assertIn("seed=1.2.1.island", world_config(env, 2, "keep"))
        self.assertIn("seed=1.3.2.island", world_config({**env, "TERRARIA_EVIL": "2"}, 2, "2"))

    def test_new_world_defaults_and_declared_switches(self):
        config = world_config({}, 2, "keep")
        self.assertIn("difficulty=0", config)
        self.assertFalse(any(s.startswith("seed") for s in config))
        env = {"TERRARIA_SEED_DRUNK": "true", "TERRARIA_JOURNEY_GODMODE": "0",
               "TERRARIA_SLOW_LIQUIDS": "true", "TERRARIA_SECURE": "false", "TERRARIA_ROLLBACKS": "5"}
        settings = world_config(env, 2, "3")
        for line in ("seed_drunk=1", "journeypermission_godmode=0", "slowliquids=1", "secure=0", "worldrollbackstokeep=5"):
            self.assertIn(line, settings)

    def test_invalid_option_never_becomes_an_extra_config_line(self):
        for env in ({"TERRARIA_SEED": "island\ndifficulty=3"}, {"TERRARIA_ROLLBACKS": "-1"}, {"TERRARIA_SECURE": "nope"}):
            with self.assertRaises(ValueError):
                world_config(env, 2, "0")

    def test_announcement_settings_use_vanilla_command_arguments(self):
        self.assertEqual(announcement_args({}), [])
        self.assertEqual(announcement_args({"TERRARIA_ANNOUNCEMENTS": "false"}), ["-disableannouncementbox"])
        self.assertEqual(announcement_args({"TERRARIA_ANNOUNCEMENT_RANGE": "100"}), ["-announcementboxrange", "100"])
