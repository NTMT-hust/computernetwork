#!/usr/bin/env bash
set -euo pipefail

# Run this script from a regular terminal. sudo can prompt there, while the
# bandwidth log remains owned by the user who started the script.
if [[ ${EUID} -eq 0 ]]; then
  TC=(tc)
else
  TC=(sudo tc)
fi

# Format: <bandwidth in kbit/s> <seconds to hold>
rm -f bw_log.csv
while read -r kbps secs; do
  echo "Setting bandwidth cap to ${kbps} kbit/s for ${secs} seconds."
  "${TC[@]}" class change dev lo parent 1: classid 1:20 \
    htb rate "${kbps}kbit" ceil "${kbps}kbit"
  echo "$(date +%s),${kbps}" >> bw_log.csv
  sleep "${secs}"
done <<'EOF'
4000 40
1000 40
400 40
2000 40
4000 40
EOF

echo "$(date +%s),0" >> bw_log.csv
echo "Bandwidth schedule finished. Log saved to $(pwd)/bw_log.csv"
