#!/bin/sh
# Exercise the packaged CLI and its private retry storage without any API access.
set -eu
image=${1:?Pass the locally built agent image}
volume=$(docker volume create)
trap 'docker volume rm "$volume" >/dev/null' EXIT

offline() {
    docker run --rm --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges --pids-limit 32 --memory 384m \
        --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m \
        --mount "type=volume,source=$volume,target=/research/working" "$@"
}

offline "$image" jackknife | offline -i --entrypoint python3 "$image" -B -S -c '
import json, sys
result = json.load(sys.stdin)["result"]
assert result["benchmark_id"] == "atsb-bto-jackknife-v1"
assert len(result["leave_one_out_means_us"]) == 17
'
body=$(offline "$image" measure container-check)
printf '%s' "$body" | offline -i --entrypoint python3 "$image" -B -S -c '
import json, os, sys
from mh370.runner import ROOT, _save_attempt, local_protocol
from validators.validate import check

assert os.geteuid() == os.getegid() == 10001
assert not any((ROOT / path).exists() for path in (".git", ".env", ".venv", "tests", "results"))
assert not list((ROOT / "working").iterdir())
body = json.load(sys.stdin)
assert body["lease_id"] == "container-check"
assert body["code_sha256"] == local_protocol()["automatic_benchmarks"]["atsb-bto-v1"]["code_sha256"]
error = check(body["result"])
if error:
    raise SystemExit(error)
_save_attempt(body)
'
printf '%s' "$body" | offline -i --entrypoint python3 "$image" -B -S -c '
import json, sys
from mh370.runner import OUTBOX
attempt, = OUTBOX.glob("*.json")
assert attempt.stat().st_mode & 0o777 == 0o600
assert json.loads(attempt.read_bytes()) == json.load(sys.stdin)
print("Validated the offline result and recovered the retry body in a fresh container.")
'
