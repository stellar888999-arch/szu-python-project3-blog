"""Start the course demo using the Python packages shipped with the project."""

import os
from pathlib import Path
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
WHEELS = ROOT / "vendor" / "wheels"


def main():
    if sys.version_info < (3, 11):
        print("Use Python 3.11 or newer. This project was tested with Python 3.12.", file=sys.stderr)
        return 1

    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(ENV)

    subprocess.run(
        [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "--no-cache-dir", "install", "--no-index", "--find-links", str(WHEELS),
         "-r", str(ROOT / "requirements.txt")],
        cwd=ROOT,
        check=True,
    )

    def manage(*args, env=None):
        return subprocess.run(
            [str(python), str(ROOT / "manage.py"), *args],
            cwd=ROOT,
            env=env,
            check=True,
        )

    if sys.argv[1:]:
        manage(*sys.argv[1:])
        return 0

    demo_env = os.environ.copy()
    demo_env.setdefault("DJANGO_DB_PATH", str(ENV / "demo.sqlite3"))
    manage("migrate", "--noinput", env=demo_env)
    manage("seed_demo", env=demo_env)
    print("Open http://127.0.0.1:8000/ in your browser. Press Ctrl+C to stop.", flush=True)
    manage("runserver", "127.0.0.1:8000", "--noreload", env=demo_env)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except KeyboardInterrupt:
        sys.exit(130)
