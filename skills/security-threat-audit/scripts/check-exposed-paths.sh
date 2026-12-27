#!/usr/bin/env bash
# Checks whether a site publishes sensitive files by URL.
# Usage: check-exposed-paths.sh [--prefix /folder]... [--wordpress] BASE_URL...
# Paths and signatures come from ../references/exposed-paths.md.
# Sends plain GETs only. Bodies stay in memory and are never printed or saved.
# Exit: 0 clean, 1 something EXPOSED, 2 usage, 3 nothing EXPOSED but some ERROR.
# Env: DELAY (seconds between requests, 0.5), TIMEOUT (seconds per request, 10).

set -u
export LC_ALL=C

DICTIONARY="$(cd "$(dirname "${BASH_SOURCE[0]}")/../references" && pwd)/exposed-paths.md"
DELAY="${DELAY:-0.5}"
TIMEOUT="${TIMEOUT:-10}"
MAX_BYTES=65536
MAX_BUNDLES=10
MAX_CONSECUTIVE_ERRORS=5

usage() {
  echo "Usage: $(basename "$0") [--prefix /folder]... [--wordpress] BASE_URL..." >&2
  exit 2
}

fail() {
  echo "$1" >&2
  exit 2
}

# Prints the lines of the fenced block with the given label.
fenced_block() {
  awk -v fence="\`\`\`$1" '$0 == fence { on = 1; next } /^```/ { on = 0 } on' "$DICTIONARY"
}

# Prints "path signature severity" for every path in the tables.
dictionary_entries() {
  awk -F'|' -v wordpress="$wordpress" '
    /^\| `[\/<]/ {
      signature = $4; severity = $5; stack = $6
      gsub(/[ `]/, "", signature); gsub(/ /, "", severity); gsub(/^ +| +$/, "", stack)
      if (stack == "WordPress" && !wordpress) next
      count = split($2, parts, "`")
      for (i = 2; i <= count; i += 2) print parts[i], signature, severity
    }' "$DICTIONARY"
}

# Sets SIGNATURE_TYPE and SIGNATURE_REGEX for a signature name.
load_signature() {
  local name type regex hex byte
  while read -r name type regex; do
    [[ "$name" == "$1" ]] || continue
    while [[ "$regex" =~ \\x([0-9a-f][0-9a-f]) ]]; do
      hex="${BASH_REMATCH[1]}"
      byte="$(printf "\\x$hex")"
      regex="${regex/\\x$hex/$byte}"
    done
    SIGNATURE_TYPE="$type"
    SIGNATURE_REGEX="$regex"
    return 0
  done <<<"$signatures"
  return 1
}

# GETs a URL. Sets STATUS, CONTENT_TYPE, REDIRECT_URL, SIZE, CURL_EXIT and BODY.
# Only the metadata touches the disk. The -q flag ignores ~/.curlrc.
request() {
  BODY="$({
    curl -q -s -g --path-as-is --proto '=http,https' \
      --connect-timeout 5 --max-time "$TIMEOUT" -r "0-$((MAX_BYTES - 1))" \
      -A 'security-threat-audit' \
      -w '%{stderr}%{http_code}\n%{content_type}\n%{redirect_url}\n%{size_download}\n' \
      "$1" 2>"$metadata"
    echo "$?" >>"$metadata"
  } | head -c "$MAX_BYTES" | tr '\000' ' ')"
  {
    read -r STATUS
    read -r CONTENT_TYPE
    read -r REDIRECT_URL
    read -r SIZE
    read -r CURL_EXIT
  } <"$metadata"
  CONTENT_TYPE="$(printf '%s' "${CONTENT_TYPE%%;*}" | tr -cd 'A-Za-z0-9/.+-' | cut -c1-60)"
  # Exit 23 means that head closed the pipe at the byte limit.
  if [[ "$CURL_EXIT" == 23 ]] || ((SIZE >= MAX_BYTES)); then SIZE="$MAX_BYTES+"; fi
  sleep "$DELAY"
}

request_failed() {
  [[ "$STATUS" == 000 || "$STATUS" == 429 ]] && return 0
  [[ "$CURL_EXIT" != 0 && "$CURL_EXIT" != 23 ]]
}

is_html() {
  printf '%s' "$BODY" | head -c 1024 |
    grep -aqiE '^[[:space:]]*<(!doctype html|html|head|body)[ >]'
}

signature_matches() {
  [[ "$1" != none ]] || return 1
  load_signature "$1"
  [[ "$SIGNATURE_TYPE" == text ]] && is_html && return 1
  # No -q: an early grep exit makes printf report a broken pipe.
  printf '%s\n' "$BODY" | grep -aE -e "$SIGNATURE_REGEX" >/dev/null
}

# 206 and 200 are the same answer, with and without support for ranges.
fingerprint() { echo "${STATUS/206/200}:$1:$(printf '%s' "$2" | cksum | tr ' ' '-')"; }
body_fingerprint() { fingerprint body "$BODY"; }
# Ignores the requested path, which many error pages print.
pathless_fingerprint() { fingerprint pathless "${BODY//"$1"/}"; }
# Keeps only the tag names, for pages with a nonce or a timestamp.
tags_fingerprint() {
  fingerprint tags "$(printf '%s' "$BODY" | grep -aoE '</?[A-Za-z][A-Za-z0-9]*')"
}

# Requests two random paths of each shape. Their lengths differ on purpose.
# If the two bodies differ but their tags do not, the error page is dynamic.
build_baseline() {
  local origin="$1" shape path first
  baseline=" "
  for shape in '/%s' '/.%s' '/%s.json'; do
    first=""
    for path in "missing-$RANDOM$RANDOM" "missing-page-$RANDOM$RANDOM"; do
      # shellcheck disable=SC2059
      path="$(printf "$shape" "$path")"
      request "$origin$path"
      request_failed && continue
      baseline+="$(body_fingerprint) $(pathless_fingerprint "$path") "
      if [[ -z "$first" ]]; then
        first="$(pathless_fingerprint "$path") $(tags_fingerprint)"
      elif [[ "${first% *}" != "$(pathless_fingerprint "$path")" ]] && is_html &&
        [[ "${first#* }" == "$(tags_fingerprint)" ]]; then
        baseline+="${first#* } "
      fi
    done
  done
}

in_baseline() { [[ "$baseline" == *" $1 "* ]]; }

# Prints the class of the last response.
classify() {
  local path="$1" signature="$2"
  case "$STATUS" in
    000 | 429) echo ERROR; return ;;
    3??) echo REDIRECT; return ;;
    404 | 410) echo "NOT EXPOSED"; return ;;
    401 | 403 | 5??) echo REVIEW; return ;;
  esac
  if in_baseline "$(body_fingerprint)" || in_baseline "$(pathless_fingerprint "$path")"; then
    echo "NOT EXPOSED"
  elif [[ "$STATUS" == 200 || "$STATUS" == 206 ]] && signature_matches "$signature"; then
    echo EXPOSED
  elif request_failed; then
    echo ERROR
  elif is_html && in_baseline "$(tags_fingerprint)"; then
    echo "NOT EXPOSED"
  else
    echo REVIEW
  fi
}

# Prints the paths of the same-origin script bundles on the home page.
discover_bundles() {
  local origin="$1" url
  request "$origin/"
  printf '%s' "$BODY" | grep -aoE "(src|href)=[\"'][^\"'?#[:space:]]+\.m?js" |
    sed -E "s/^(src|href)=[\"']//" | sort -u |
    while read -r url; do
      url="${url#"$origin"}"
      [[ "$url" == *://* || "$url" == //* ]] && continue
      url="${url#.}"
      echo "/${url#/}"
    done | head -n "$MAX_BUNDLES"
}

# Prints the entries for one origin with every placeholder replaced.
expand_entries() {
  local origin="$1" domain bundles path signature severity value
  domain="${origin#*://}"
  domain="${domain%%:*}"
  domain="${domain#www.}"
  bundles="$(discover_bundles "$origin")"
  while read -r path signature severity; do
    case "$path" in
      '<prefix>'*)
        for value in $prefixes; do echo "$value${path#<prefix>} $signature $severity"; done ;;
      '<bundle>'*)
        for value in $bundles; do echo "$value${path#<bundle>} $signature $severity"; done ;;
      *) echo "${path/<domain>/$domain} $signature $severity" ;;
    esac
  done <<<"$entries" | awk '!seen[$1]++'
}

print_row() { printf '%-12s %-6s %-26s %-8s %-17s %-8s %s\n' "$@"; }

check_origin() {
  local origin="$1" paths path signature severity class matched note target
  local exposed=0 review=0 redirect=0 not_exposed=0 error=0 total=0
  local consecutive_errors=0 stopped=""

  echo "== $origin"
  build_baseline "$origin"
  [[ "$baseline" == " " ]] && stopped="the baseline requests failed"
  paths="$(expand_entries "$origin")"

  print_row CLASS STATUS CONTENT-TYPE BYTES SIGNATURE SEVERITY PATH
  while read -r path signature severity; do
    total=$((total + 1))
    if [[ -n "$stopped" ]]; then
      error=$((error + 1))
      print_row ERROR - - - - "$severity" "$path (not requested)"
      continue
    fi

    request "$origin$path"
    class="$(classify "$path" "$signature")"
    matched="-"
    note=""
    case "$class" in
      EXPOSED) exposed=$((exposed + 1)); matched="$signature" ;;
      REVIEW) review=$((review + 1)) ;;
      REDIRECT)
        redirect=$((redirect + 1))
        # Keep the host only: no credentials, path or query string.
        target="${REDIRECT_URL#*://}"
        target="${target%%[/?#]*}"
        note=" -> $(printf '%s' "${target##*@}" | tr -cd 'A-Za-z0-9.:_-')" ;;
      ERROR) error=$((error + 1)) ;;
      *) not_exposed=$((not_exposed + 1)) ;;
    esac
    print_row "$class" "$STATUS" "${CONTENT_TYPE:--}" "$SIZE" "$matched" "$severity" "$path$note"

    if [[ "$class" != ERROR ]]; then
      consecutive_errors=0
      continue
    fi
    consecutive_errors=$((consecutive_errors + 1))
    if ((consecutive_errors >= MAX_CONSECUTIVE_ERRORS)); then
      # A firewall can drop only the suspicious paths, so ask for a neutral one.
      request "$origin/missing-$RANDOM$RANDOM"
      request_failed && stopped="$consecutive_errors requests in a row failed"
      consecutive_errors=0
    fi
  done <<<"$paths"

  [[ -n "$stopped" ]] && echo "Stopped early: $stopped. The remaining paths count as ERROR."
  echo "SUMMARY $origin paths=$total EXPOSED=$exposed REVIEW=$review REDIRECT=$redirect NOT_EXPOSED=$not_exposed ERROR=$error"
  echo
  ((exposed > 0)) && any_exposed=1
  ((error > 0)) && any_error=1
}

wordpress=""
prefixes=""
origins=()
while (($# > 0)); do
  case "$1" in
    --prefix)
      [[ "${2:-}" =~ ^/?[A-Za-z0-9._/-]+$ ]] || usage
      value="/${2#/}"
      prefixes+=" ${value%/}"
      shift ;;
    --wordpress) wordpress=1 ;;
    http://* | https://*)
      [[ "${1%/}" =~ ^https?://[A-Za-z0-9.-]+(:[0-9]+)?$ ]] ||
        fail "Pass only the scheme, host and port, for example https://example.com"
      origins+=("${1%/}") ;;
    *) usage ;;
  esac
  shift
done
((${#origins[@]} > 0)) || usage
[[ -r "$DICTIONARY" ]] || fail "Cannot read $DICTIONARY"

prefixes="$(fenced_block prefixes) $prefixes"
signatures="$(fenced_block signatures)"
entries="$(dictionary_entries)"
[[ -n "$entries" ]] || fail "No paths found in $DICTIONARY"
while read -r path signature _; do
  [[ "$signature" == none ]] || load_signature "$signature" ||
    fail "Unknown signature '$signature' for $path in $DICTIONARY"
done <<<"$entries"

metadata="$(mktemp)" || fail "Cannot create a temporary file"
trap 'rm -f "$metadata"' EXIT
trap 'exit 130' INT TERM

any_exposed=0
any_error=0
for origin in "${origins[@]}"; do check_origin "$origin"; done
((any_exposed)) && exit 1
((any_error)) && exit 3
exit 0
