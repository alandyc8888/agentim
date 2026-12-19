from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile, time, unittest
from wake import claim, choose


class Trial(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(choose(["silent-check"]), "manual")
        self.assertEqual(choose(["private-callback", "completion"]), "completion")
        self.assertEqual(
            choose(["completion", "private-callback", "silent-check"]), "file"
        )

    def test_claim(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            self.assertEqual(claim(home, time.time() + 60), "IDLE")
            (home / ".muse-wake").touch()
            self.assertEqual(claim(home, 0), "EXPIRED")
            with ThreadPoolExecutor(6) as pool:
                result = list(
                    pool.map(lambda _: claim(home, time.time() + 60), range(10))
                )
            self.assertEqual(result.count("WAKE"), 1)
            self.assertEqual(result.count("IDLE"), 9)
