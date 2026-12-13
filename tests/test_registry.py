"""The dispatch table decides everything downstream, so it gets real assertions."""

import unittest

from seclint import registry


class PatternMatching(unittest.TestCase):
    def test_dockerfile_patterns(self):
        engine = registry.BY_NAME["dockerfile"]
        self.assertTrue(engine.matches("Dockerfile"))
        self.assertTrue(engine.matches("services/api/Dockerfile"))
        self.assertTrue(engine.matches("Dockerfile.prod"))
        self.assertFalse(engine.matches("docker-compose.yml"))

    def test_sshd_patterns(self):
        engine = registry.BY_NAME["sshd"]
        self.assertTrue(engine.matches("etc/ssh/sshd_config"))
        self.assertTrue(engine.matches("sshd_config"))
        self.assertFalse(engine.matches("ssh_config"))

    def test_cron_patterns(self):
        engine = registry.BY_NAME["cron"]
        self.assertTrue(engine.matches("crontab"))
        self.assertTrue(engine.matches("etc/cron.d/backup"))
        self.assertFalse(engine.matches("cronjob.yaml"))

    def test_basename_match_does_not_require_full_path(self):
        engine = registry.BY_NAME["dockerfile"]
        self.assertTrue(engine.matches("a/b/c/Dockerfile"))


class Selection(unittest.TestCase):
    def test_all_engines_when_unfiltered(self):
        self.assertEqual(registry.select(()), registry.ENGINES)

    def test_unknown_name_raises(self):
        with self.assertRaises(KeyError):
            registry.select(("nosuch",))

    def test_subset_order_is_preserved(self):
        chosen = registry.select(("cron", "dockerfile"))
        self.assertEqual([engine.name for engine in chosen], ["cron", "dockerfile"])


if __name__ == "__main__":
    unittest.main()