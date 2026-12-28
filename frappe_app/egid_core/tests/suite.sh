#!/usr/bin/env bash
# One acceptance suite on the disposable test site, and then only the jobs that it left waiting are taken away. See queue_ledger.py
# Run in the folder of the bench: bash apps/egid_core/egid_core/tests/suite.sh <module.function> [more words for `bench execute`]
set -uo pipefail
site="${EGID_TEST_SITE:-egid.local}"
name="$*"
words="$(python3 -c 'import json, sys; print(json.dumps({"suite": sys.argv[1]}))' "$name")"
bench --site "$site" execute egid_core.tests.queue_ledger.before --kwargs "$words" || exit 1
bench --site "$site" execute "$@"
result=$?
words="$(python3 -c 'import json, sys; print(json.dumps({"suite": sys.argv[1], "result": "passed" if sys.argv[2] == "0" else "failed"}))' "$name" "$result")"
bench --site "$site" execute egid_core.tests.queue_ledger.after --kwargs "$words" || [ "$result" -ne 0 ] || result=1
exit "$result"
