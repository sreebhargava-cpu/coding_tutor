"""Build the complete service without loading secrets or creating a database."""

from pathlib import Path
import shutil
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    frontend = root / "frontend"
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not npm:
        raise RuntimeError("Node.js 24 and npm are required to build the frontend.")

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", "backend/requirements.txt"],
        cwd=root,
        check=True,
    )
    subprocess.run([npm, "ci"], cwd=frontend, check=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)

    # A healthy API alone cannot detect a missing frontend or Python runtime.
    for asset in ("index.html", "python/pyodide.mjs", "python/pyodide.asm.wasm",
                  "python/python_stdlib.zip"):
        if not (frontend / "dist" / asset).is_file():
            raise RuntimeError(f"Build is missing required frontend asset: {asset}")
    print("Frontend and Python runtime are ready; the database is initialized at startup.")


if __name__ == "__main__":
    main()
