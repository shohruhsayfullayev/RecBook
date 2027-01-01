import os
import shlex
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from config.local import configure


@patch.dict(os.environ, {}, clear=True)
class LocalStartupTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="recbook test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cluster = self.root / ".pgdata"
        self.cluster.mkdir()
        (self.cluster / "PG_VERSION").touch()
        self.env = self.root / ".env"
        self.env.write_text(
            'export DEBUG=1\nexport PGHOST="$PWD/.pgdata"\nexport PGPORT=55439\n'
        )

    @patch("config.local.subprocess.run")
    def test_cold_start_from_another_directory(self, run):
        os.environ.update(DEBUG="0", PGDATABASE="other", PGHOST="localhost")
        run.return_value.returncode = 3
        configure("runserver", self.root)
        self.assertEqual(os.environ["DEBUG"], "1")
        self.assertEqual(os.environ["PGDATABASE"], "recbook")
        self.assertEqual(os.environ["PGHOST"], str(self.cluster))
        self.assertEqual(run.call_count, 2)
        args = run.call_args.args[0]
        self.assertEqual(
            shlex.split(args[args.index("-o") + 1]),
            ["-k", str(self.cluster), "-h", "", "-p", "55439"],
        )
        self.assertEqual(args[-2:], ["-w", "start"])

    @patch("config.local.subprocess.run")
    def test_running_database_is_not_restarted(self, run):
        run.return_value.returncode = 0
        configure("runserver", self.root)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-1], "status")

    @patch("config.local.subprocess.run")
    def test_external_database_and_management_commands(self, run):
        os.environ["PGHOST"] = "ci"
        configure("test", self.root)
        self.assertEqual(os.environ["PGHOST"], "ci")
        self.env.write_text("PGHOST=localhost\nDEBUG=1\n")
        configure("runserver", self.root)
        self.assertEqual(os.environ["PGHOST"], "localhost")
        run.assert_not_called()

    @patch("config.local.subprocess.run")
    def test_no_start_without_local_debug_config(self, run):
        self.env.write_text("PGHOST=.pgdata\nDEBUG=0\n")
        configure("runserver", self.root)
        self.env.unlink()
        configure("runserver", self.root)
        run.assert_not_called()
