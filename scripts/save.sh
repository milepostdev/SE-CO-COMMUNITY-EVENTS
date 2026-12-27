#!/usr/bin/env bash
# Used by GitHub Actions: save.sh "Commit message" command...
# Runs the command on the newest data and pushes the result. If another run saved first, it starts over
# on that newer data, so no change is lost.
set -u
main() { # a function, so bash has read all of it before git replaces this file
message=$1; shift
git config user.name "events-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
for try in 1 2 3 4 5 6; do
  git fetch -q origin main && git reset -q --hard origin/main
  "$@" || exit 1
  git add data
  git diff --cached --quiet && exit 0
  git commit -qm "$message"
  git push -q origin HEAD:main && exit 0
  sleep $((try * 2))
done
exit 1
}
main "$@"
