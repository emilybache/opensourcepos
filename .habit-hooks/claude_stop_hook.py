"""Claude Code Stop hook: run habit-hooks and send enforced findings back to Claude.

Exit code 2 blocks the stop and hands stderr to Claude as feedback. If Claude has
already been sent back once in this turn (stop_hook_active) and the findings remain,
the stop is allowed and the user is told instead, so the hook can never loop forever.
"""

import json
import os
import subprocess
import sys

FINDINGS = 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    hook_input = json.loads(sys.stdin.read() or "{}")
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    # Without this, habit-hooks writes in the Windows code page when its output is captured.
    child_env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        result = subprocess.run(
            ["habit-hooks", "--all"],
            check=False,
            cwd=project_dir,
            env=child_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        print(json.dumps({"systemMessage": "habit-hooks is not installed or not on PATH."}))
        return 0

    if result.returncode == 0:
        return 0

    report = (result.stdout + result.stderr).strip()
    if result.returncode == FINDINGS and not hook_input.get("stop_hook_active"):
        print(f"habit-hooks found code smells. Fix them before finishing:\n\n{report}", file=sys.stderr)
        return 2

    summary = "still has findings" if result.returncode == FINDINGS else f"failed (exit {result.returncode})"
    print(json.dumps({"systemMessage": f"habit-hooks {summary}:\n{report}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
