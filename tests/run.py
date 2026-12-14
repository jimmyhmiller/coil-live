#!/usr/bin/env python3
"""Run the README against a private copy of the example and the real Live client."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "counter"
COIL = shutil.which(os.environ.get("COIL", "coil"))
if not COIL:
    raise SystemExit("Put coil on PATH or set COIL to the compiler path")
COIL = str(Path(COIL).resolve())


def run(cwd, *cmd, status=0):
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=900)
    if result.returncode != status:
        raise AssertionError(f"{cmd} returned {result.returncode}\n{result.stdout}{result.stderr}")
    return (result.stdout + result.stderr).strip()


def expect(got, wanted):
    if got != wanted:
        raise AssertionError(f"expected {wanted!r}, got {got!r}")


@contextmanager
def running(work, executable):
    """Keep stdout and stderr separate to check the counter and the diagnostics."""
    output, errors = work / "out", work / "errors"
    port = work / ".nrepl-port"
    port.unlink(missing_ok=True)
    env = dict(os.environ, LIVE_WATCH="1", LIVE_NREPL_PORT="0")
    env.pop("LIVE_STATE", None)
    with output.open("w") as out, errors.open("w") as err:
        process = subprocess.Popen([executable], cwd=work, stdout=out, stderr=err, env=env)

    def wait(message, ready):
        deadline = time.monotonic() + 45
        while process.poll() is None:
            numbers = [int(x) for x in output.read_text().splitlines() if x.isdigit()]
            if ready(numbers, errors.read_text()):
                return numbers
            if time.monotonic() > deadline:
                break
            time.sleep(0.05)
        raise AssertionError(f"{message}\n{output.read_text()}\n{errors.read_text()}")

    try:
        yield wait
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def check(work):
    shutil.copytree(EXAMPLE / "src", work / "src")
    shutil.copyfile(EXAMPLE / "Coil.toml", work / "Coil.toml")
    source = work / "src" / "main.coil"
    original = source.read_text()
    readme = (ROOT / "README.md").read_text()
    snippet = readme.split("```clojure\n", 1)[1].split("```", 1)[0]
    expect(snippet, original)
    profile = readme.split("```toml\n", 1)[1].split("```", 1)[0]
    manifest = (work / "Coil.toml").read_text()
    expect(manifest[manifest.index("[dependencies]"):], profile.replace("../coil-live", "../.."))
    client = work / "live"
    run(ROOT / "tools" / "live", COIL, "build", "-o", client)
    run(work, COIL, "build", "--profile", "live", "-o", "counter", "--emit-state", "counter.state")

    def send(code, status=0):
        return run(work, client, "eval", code, "counter.main", status=status)

    def change(amount):
        source.write_text(original.replace("(+ n 1)", f"(+ n {amount})"))

    with running(work, "./counter") as wait:
        start = wait("counter did not start", lambda ns, _: len(ns) >= 3)
        expect(start[:3], [1, 2, 3])
        change(10)
        nums = wait("save was not applied", lambda ns, _: len(ns) > 3 and ns[-1] - ns[-2] == 10)
        first_edit = next(i for i in range(1, len(nums)) if nums[i] - nums[i - 1] == 10)
        expect(nums[:first_edit], list(range(1, first_edit + 1)))
        expect(nums[first_edit:], list(range(first_edit + 10, nums[-1] + 1, 10)))
        expect(send("(step 100)"), "110")
        change("missing")
        wait("missing diagnostic", lambda _, err: "missing" in err and "main.coil" in err)
        expect(send("(step 100)"), "110")
        change(2)
        wait("corrected save was not applied", lambda ns, _: ns[-1] - ns[-2] == 2)
        expect(send("(step 100)"), "102")
        run(work, COIL, "check", "--profile", "live")
        print("Counter, rejected save and recovery passed", flush=True)

        run(work, client, "hold")
        change(4)
        run(work, client, "sync", status=1)
        expect(send("(step 100)"), "102")
        run(work, client, "land")
        expect(send("(step 100)"), "104")
        print("Held edits passed", flush=True)

        send("(defn step [(n i64)] (-> i64) (+ n 5))")
        expect(send("(step 100)"), "105")
        wait("REPL edit was not applied", lambda ns, _: ns[-1] - ns[-2] == 5)
        expect(source.read_text(), original.replace("(+ n 1)", "(+ n 4)"))
        print("REPL edit without a file change passed", flush=True)

        send('(import "coil.var" :use [Var var-static])')
        send("(defstruct Player [(score i64)])")
        send("(def player (var-static Player (Player :score 7)))")
        send("(set player (Player :score 42))")
        expect(send("(.score (get player))"), "42")
        refused = send("(defstruct Player [(score i64) (level i64)])", status=1)
        if "level" not in refused:
            raise AssertionError(refused)
        expect(send("(.score (get player))"), "42")
        send("(defstruct Player [(score i64) (level i64 :default 1)])")
        expect(send("(.score (get player))"), "42")
        expect(send("(.level (get player))"), "1")
        print("Player migration passed", flush=True)

    source.write_text(original)
    run(work, COIL, "build", "--release")
    with running(work, "./build/release/counter") as wait:
        nums = wait("release did not count", lambda ns, _: len(ns) >= 2)
        expect(nums[:2], [1, 2])
        expect((work / ".nrepl-port").exists(), False)
    print("Release build without the REPL passed", flush=True)


if __name__ == "__main__":
    # Keep the same two-level relative path to the library as examples/counter.
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="counter-", dir=ROOT / "build") as directory:
        check(Path(directory))
