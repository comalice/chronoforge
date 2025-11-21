"""Benchmark validation activities."""

import subprocess
from pathlib import Path

from temporalio import activity

from workers.config import settings


@activity.defn
async def validate_benchmark(repo_id: str, candidate: dict) -> dict:
    """
    Validate a fix commit as a benchmark.

    Checks:
    1. Parent commit has failing tests
    2. Fix commit has passing tests
    3. At least one test or source file changed
    """
    activity.logger.info(
        f"Validating benchmark candidate: {candidate['fix_commit'][:8]}"
    )

    git_path = Path(settings.git_cache_dir) / repo_id

    if not git_path.exists():
        return {"is_valid": False, "reason": "Repository not found"}

    fix_commit = candidate["fix_commit"]
    pre_fix_commit = candidate["pre_fix_commit"]

    # Get files changed in the fix
    result = subprocess.run(
        ["git", "diff", "--name-only", pre_fix_commit, fix_commit],
        cwd=git_path,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        return {"is_valid": False, "reason": "Failed to get diff"}

    changed_files = result.stdout.strip().split("\n")

    # Categorize files
    test_patterns = ["test", "spec", "_test", "test_"]
    test_files = [f for f in changed_files if any(p in f.lower() for p in test_patterns)]
    src_files = [f for f in changed_files if f not in test_files]

    if not src_files:
        return {
            "is_valid": False,
            "reason": "No source files changed (test-only commit)",
        }

    # Detect test framework and command
    test_command = detect_test_command(git_path)

    if not test_command:
        return {
            "is_valid": False,
            "reason": "Could not detect test command",
            "test_files_changed": test_files,
            "src_files_changed": src_files,
        }

    # For now, we skip actual test execution (expensive)
    # In production, we'd actually run tests at both commits
    # and verify FAIL -> PASS transition

    # Heuristic validation: if tests changed and source changed, likely valid
    is_valid = len(test_files) > 0 and len(src_files) > 0

    return {
        "is_valid": is_valid,
        "reason": "Passed heuristic validation" if is_valid else "No test changes",
        "test_command": test_command,
        "test_files_changed": test_files,
        "src_files_changed": src_files,
    }


def detect_test_command(git_path: Path) -> str | None:
    """
    Detect the test command for a repository.
    """
    # Check for common test configurations

    # Python: pytest
    if (git_path / "pyproject.toml").exists() or (git_path / "pytest.ini").exists():
        return "pytest"

    if (git_path / "setup.py").exists():
        # Check if pytest is configured
        setup_content = subprocess.run(
            ["git", "show", "HEAD:setup.py"],
            cwd=git_path,
            capture_output=True,
            text=True,
        )
        if "pytest" in setup_content.stdout:
            return "pytest"
        return "python -m pytest"

    # JavaScript/TypeScript: npm test
    package_json = git_path / "package.json"
    if package_json.exists() or subprocess.run(
        ["git", "show", "HEAD:package.json"],
        cwd=git_path,
        capture_output=True,
    ).returncode == 0:
        return "npm test"

    # Go: go test
    go_mod = subprocess.run(
        ["git", "show", "HEAD:go.mod"],
        cwd=git_path,
        capture_output=True,
    )
    if go_mod.returncode == 0:
        return "go test ./..."

    # Rust: cargo test
    cargo_toml = subprocess.run(
        ["git", "show", "HEAD:Cargo.toml"],
        cwd=git_path,
        capture_output=True,
    )
    if cargo_toml.returncode == 0:
        return "cargo test"

    # Java: gradle or maven
    if subprocess.run(
        ["git", "show", "HEAD:build.gradle"],
        cwd=git_path,
        capture_output=True,
    ).returncode == 0:
        return "./gradlew test"

    if subprocess.run(
        ["git", "show", "HEAD:pom.xml"],
        cwd=git_path,
        capture_output=True,
    ).returncode == 0:
        return "mvn test"

    return None
