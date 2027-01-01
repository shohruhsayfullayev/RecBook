"""Local management-command setup. Production WSGI and ASGI bypass this module."""

import os
import shlex
import subprocess
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = {
    "SECRET_KEY",
    "DEBUG",
    "ALLOWED_HOSTS",
    "PGDATABASE",
    "PGHOST",
    "PGPORT",
    "PGUSER",
    "PGPASSWORD",
}


def configure(command, root=ROOT):
    """Read settings as data, including the original launcher's $PWD socket path."""
    values = dotenv_values(root / ".env", interpolate=False)
    local = root / ".pgdata"
    if values.get("PGHOST") in {"$PWD/.pgdata", "${PWD}/.pgdata", ".pgdata"}:
        values["PGHOST"] = str(local)

    # Local runserver should be reproducible even in a shell set up for another DB.
    # Other management commands allow explicit environment overrides (e.g. CI).
    serving = command == "runserver"
    private = values.get("PGHOST") == str(local)
    if serving and private:
        values.setdefault("PGDATABASE", "recbook")
        values.setdefault("PGUSER", "")
        values.setdefault("PGPASSWORD", "")
        values.setdefault("PGPORT", "55439")

    for name in SETTINGS & values.keys():
        if values[name] is not None and (serving or name not in os.environ):
            os.environ[name] = values[name]

    if serving and private and os.environ.get("DEBUG") == "1":
        start_postgres(local, os.environ["PGPORT"])


def start_postgres(directory, port):
    """Only manage an existing, explicitly selected project-local cluster."""
    if not (directory / "PG_VERSION").is_file():
        raise SystemExit(f"No PostgreSQL cluster in {directory}. Check PGHOST in .env.")
    if not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise SystemExit("Set PGPORT in .env to a port between 1 and 65535.")

    ctl = ["pg_ctl", "-D", str(directory)]
    try:
        status = subprocess.run([*ctl, "status"], stdout=subprocess.DEVNULL)
        if status.returncode == 0:
            return
        if status.returncode != 3:  # pg_ctl reports 3 when the cluster is stopped.
            raise SystemExit("Could not check the local PostgreSQL cluster.")
        options = shlex.join(["-k", str(directory), "-h", "", "-p", port])
        log = directory / "server.log"
        subprocess.run([*ctl, "-l", str(log), "-o", options, "-w", "start"], check=True)
    except FileNotFoundError:
        raise SystemExit(
            "Add PostgreSQL's bin directory to PATH so pg_ctl is available."
        )
    except subprocess.CalledProcessError:
        raise SystemExit(f"Could not start PostgreSQL. Check {log}.")
