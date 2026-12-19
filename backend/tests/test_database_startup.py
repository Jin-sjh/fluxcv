"""回归测试：模块导入时按文件加载档案，不因辅助函数尚未定义而静默失败。"""

import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_import_loads_legacy_profiles(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "user_alice.json").write_text(
        json.dumps({
            "user_id": "alice",
            "user_profile": {
                "basic_info": {"name": "Alice", "phone": "", "email": ""},
                "education": [],
                "skills": [],
                "honors": [],
                "default_scenario": "social",
            },
        }),
        encoding="utf-8",
    )
    env_file = tmp_path / "empty.env"
    env_file.write_text("", encoding="utf-8")
    env = os.environ.copy()
    env["DATA_DIR"] = str(data_dir)
    env["FLUXCV_ENV_FILE"] = str(env_file)
    env["PYTHONPATH"] = str(BACKEND_DIR)

    code = (
        "import json; from app import database; "
        "print(json.dumps(sorted(database._memory_storage['profiles'])))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.strip().splitlines()[-1]) == ["alice"]
