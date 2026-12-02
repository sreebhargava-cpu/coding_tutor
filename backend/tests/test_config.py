"""Resolve each project's own .env without reading the developer's credentials."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    'root_key,backend_key,process_key,expected',
    [
        ('root-test-key', None, None, 'root-test-key'),
        (None, 'backend-test-key', None, 'backend-test-key'),
        ('root-test-key', 'backend-test-key', None, 'root-test-key'),
        ('root-test-key', 'backend-test-key', 'process-test-key', 'process-test-key'),
    ],
)
def test_project_env_loading(tmp_path, root_key, backend_key, process_key, expected):
    project = tmp_path / 'project'
    app = project / 'backend' / 'app'
    app.mkdir(parents=True)
    config = app / 'config.py'
    shutil.copyfile(Path(__file__).parents[1] / 'app' / 'config.py', config)
    for folder, key in [(project, root_key), (project / 'backend', backend_key)]:
        if key:
            (folder / '.env').write_text(f'GEMINI_API_KEY={key}\n', encoding='utf-8')
    env = os.environ.copy()
    env.pop('GEMINI_API_KEY', None)
    if process_key:
        env['GEMINI_API_KEY'] = process_key
    script = (
        'import runpy, sys; '
        'settings = runpy.run_path(sys.argv[1])["settings"]; '
        'assert settings.GEMINI_API_KEY == sys.argv[2]'
    )
    result = subprocess.run(
        [sys.executable, '-c', script, str(config), expected],
        env=env, cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
