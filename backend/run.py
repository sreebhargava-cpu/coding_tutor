
import uvicorn
import os
import sys
import subprocess

# Ensure backend directory is on Python path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

# Build the frontend from the currently checked-out branch
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")

print("Building frontend from current branch...")

subprocess.run(
    ["npm", "run", "build"],
    cwd=FRONTEND_DIR,
    check=True
)

print("Frontend build complete. Starting backend on http://localhost:8000")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

