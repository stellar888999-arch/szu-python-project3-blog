"""Launch the course blog. Reuse Django if available, otherwise use local wheels."""

import os
from pathlib import Path
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
WHEELS = ROOT / "vendor" / "wheels"


def interpreter():
    """Prefer an existing environment. The offline fallback never uses an index."""
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    for candidate in (python, Path(sys.executable)):
        if candidate.is_file():
            probe = subprocess.run(
                [str(candidate), "-c",
                 "import django, sqlparse, asgiref, zoneinfo; "
                 "zoneinfo.ZoneInfo('Asia/Shanghai'); "
                 "raise SystemExit(django.get_version() != '5.2.20')"],
                cwd=ROOT, stderr=subprocess.DEVNULL,
            )
            if probe.returncode == 0:
                return candidate
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(ENV)
    subprocess.run(
        [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "--no-cache-dir", "install", "--no-index", "--find-links", str(WHEELS),
         "-r", str(ROOT / "requirements.txt")],
        cwd=ROOT, check=True,
    )
    return python


def main():
    if sys.version_info < (3, 11):
        sys.exit("Use Python 3.11 or newer. Tested with Python 3.12.")
    python = interpreter()

    def manage(*args, env=None):
        subprocess.run([str(python), str(ROOT / "manage.py"), *args],
                       cwd=ROOT, env=env, check=True)

    if sys.argv[1:]:
        manage(*sys.argv[1:])
        return

    # Never seed a database selected for development or manual coursework.
    demo_dir = ROOT / ".demo"
    demo_dir.mkdir(exist_ok=True)
    demo_env = dict(os.environ, DJANGO_DB_PATH=str(demo_dir / "demo.sqlite3"))
    manage("migrate", "--noinput", env=demo_env)
    manage("seed_demo", env=demo_env)
    print("Open http://127.0.0.1:8000/ in your browser. Press Ctrl+C to stop.", flush=True)
    manage("runserver", "127.0.0.1:8000", "--noreload", env=demo_env)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except KeyboardInterrupt:
        sys.exit(130)
