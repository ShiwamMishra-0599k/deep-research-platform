#!/usr/bin/env bash
# Blocks a few destructive shell commands. Exit code 2 = blocked. A guard rail, not a sandbox.
cmd=$(node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{try{process.stdout.write(JSON.parse(s).tool_input.command||"")}catch{}})')
pattern='rm[[:space:]]+-[a-zA-Z]*(rf|fr)[a-zA-Z]*[[:space:]]+["'\'']?(/|~|\$HOME|\.\.?)/?["'\'']?([[:space:];&|]|$)|git[[:space:]]+push[^;&|]*[[:space:]](--force|-f)([[:space:]]|$)|git[[:space:]]+reset[[:space:]]+--hard|(curl|wget)[^;&|]*\|[[:space:]]*(ba)?sh([[:space:]]|$)'
if printf '%s' "$cmd" | grep -Eq "$pattern"; then
  echo "Blocked by .claude/hooks/validate-bash.sh: destructive command. Ask the user to run it if intended." >&2
  exit 2
fi
exit 0
