import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

JUDGE0_URL = os.environ.get("JUDGE0_URL", "https://judge0-ce.p.rapidapi.com")
JUDGE0_API_KEY = os.environ.get("JUDGE0_API_KEY", "")
JUDGE0_HOST = os.environ.get("JUDGE0_HOST", "judge0-ce.p.rapidapi.com")

# The local runner executes player code on YOUR machine. It is OFF unless you
# explicitly set ALLOW_LOCAL_RUNNER=1 (use only on your own PC for testing).
ALLOW_LOCAL_RUNNER = os.environ.get("ALLOW_LOCAL_RUNNER", "") == "1"

MAX_OUTPUT_CHARS = 200_000

LANGUAGE_IDS = {
    "python": 71,      # Python 3.8.1
    "cpp": 54,         # C++ (GCC 9.2.0)
    "java": 62,        # Java (OpenJDK 13.0.1)
    "javascript": 63,  # Node.js 12.14.0
}


def _normalize_output(raw_text):
    text = (raw_text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        return text


def _limit_resources():
    """POSIX only: cap memory, CPU, processes and file size for player code."""
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))


def _clean_env():
    """Child process gets NO secrets (SECRET_KEY, DATABASE_URL, API keys...)."""
    env = {"PYTHONIOENCODING": "utf-8"}
    for key in ("SYSTEMROOT", "PATH"):  # SYSTEMROOT is required for Python on Windows
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _run_local_python(full_code, stdin_data, time_limit_sec):
    """Dev-only fallback runner. NOT a real sandbox - use Judge0 in production."""
    if not ALLOW_LOCAL_RUNNER:
        return {
            "verdict": "Runtime Error",
            "stdout": "",
            "stderr": "Code runner is not configured (set JUDGE0_API_KEY).",
            "time_ms": 0.0,
        }

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as workdir:
        path = os.path.join(workdir, "solution.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(full_code)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", path],   # -I: isolated mode (ignores env vars / user site)
                input=stdin_data,
                text=True,
                capture_output=True,
                timeout=time_limit_sec,
                cwd=workdir,
                env=_clean_env(),
                preexec_fn=_limit_resources if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return {"verdict": "TLE", "stdout": "", "stderr": "Time Limit Exceeded",
                    "time_ms": round(time_limit_sec * 1000, 2)}

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    if proc.returncode != 0:
        return {"verdict": "Runtime Error", "stdout": "", "stderr": proc.stderr, "time_ms": elapsed_ms}
    if len(proc.stdout) > MAX_OUTPUT_CHARS:
        return {"verdict": "Runtime Error", "stdout": "", "stderr": "Output too large", "time_ms": elapsed_ms}
    return {"verdict": "OK", "stdout": proc.stdout, "stderr": "", "time_ms": elapsed_ms}


def _run_judge0_single(full_code, stdin_data, language, time_limit_sec):
    if not JUDGE0_API_KEY:
        return _run_local_python(full_code, stdin_data, time_limit_sec)

    payload = json.dumps({
        "language_id": LANGUAGE_IDS.get(language, 71),
        "source_code": full_code,
        "stdin": stdin_data,
        "cpu_time_limit": time_limit_sec,
        "memory_limit": 128000,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{JUDGE0_URL}/submissions?base64_encoded=false&wait=true",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-RapidAPI-Key": JUDGE0_API_KEY,
            "X-RapidAPI-Host": JUDGE0_HOST,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {"verdict": "Runtime Error", "stdout": "", "stderr": f"Judge service unavailable: {exc}", "time_ms": 0.0}

    status_id = data.get("status", {}).get("id", 0)
    time_ms = round(float(data.get("time") or 0) * 1000, 2)

    if status_id == 3:
        return {"verdict": "OK", "stdout": data.get("stdout") or "", "stderr": "", "time_ms": time_ms}
    elif status_id == 5:
        return {"verdict": "TLE", "stdout": "", "stderr": "Time Limit Exceeded", "time_ms": time_ms}
    else:
        err = data.get("stderr") or data.get("compile_output") or data.get("message") or "Runtime Error"
        return {"verdict": "Runtime Error", "stdout": "", "stderr": err, "time_ms": time_ms}


def evaluate_submission(problem, language, user_code, is_sample_run=False):
    """Runs user_code against sample or all test cases and returns aggregated verdict & stats.

    Hidden test cases never leak: for non-sample runs the details only contain
    the case number, never the input, expected output, actual output or stderr.
    """
    qs = problem.test_cases.filter(is_sample=True) if is_sample_run else problem.test_cases.all()
    test_cases = list(qs.order_by("id"))
    total_cases = len(test_cases)

    if total_cases == 0:
        return {
            "verdict": "Runtime Error",
            "passed_cases": 0,
            "total_cases": 0,
            "execution_time_ms": 0.0,
            "details": "No test cases configured for this problem.",
        }

    driver_template = problem.driver_code.get(language, "{USER_CODE}")
    full_code = driver_template.replace("{USER_CODE}", user_code)
    time_limit_sec = max(1.0, problem.time_limit_ms / 1000.0)

    passed_cases = 0
    max_time_ms = 0.0

    for idx, tc in enumerate(test_cases, start=1):
        res = _run_judge0_single(full_code, tc.input_data, language, time_limit_sec)
        max_time_ms = max(max_time_ms, res["time_ms"])
        # Only sample cases may reveal details (a sample case is public anyway).
        show_detail = tc.is_sample

        if res["verdict"] != "OK":
            detail = (f"Failed on Case #{idx}: {res['stderr'][:200]}" if show_detail
                      else f"{res['verdict']} on hidden Case #{idx}")
            return {
                "verdict": res["verdict"],
                "passed_cases": passed_cases,
                "total_cases": total_cases,
                "execution_time_ms": max_time_ms,
                "details": detail,
            }

        actual = _normalize_output(res["stdout"])
        expected = _normalize_output(tc.expected_output)

        if actual != expected:
            detail = (f"Wrong Answer on Case #{idx}: expected {expected}, got {actual}" if show_detail
                      else f"Wrong Answer on hidden Case #{idx}")
            return {
                "verdict": "Wrong Answer",
                "passed_cases": passed_cases,
                "total_cases": total_cases,
                "execution_time_ms": max_time_ms,
                "details": detail,
            }

        passed_cases += 1

    return {
        "verdict": "Accepted",
        "passed_cases": passed_cases,
        "total_cases": total_cases,
        "execution_time_ms": max_time_ms,
        "details": f"Passed all {total_cases}/{total_cases} test cases!",
    }