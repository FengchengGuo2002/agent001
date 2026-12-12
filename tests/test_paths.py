from app.paths import PROJECT_ROOT

def test_project_root_holds_config():
    assert (PROJECT_ROOT / "pyproject.toml").exists()
    assert (PROJECT_ROOT / "checkpoints.db").parent == PROJECT_ROOT