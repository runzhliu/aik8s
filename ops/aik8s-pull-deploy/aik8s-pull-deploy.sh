#!/usr/bin/env bash
set -euo pipefail

readonly DEPLOY_ROOT="${DEPLOY_ROOT:-/srv/aik8s}"
readonly RELEASES_DIR="$DEPLOY_ROOT/releases"
readonly INCOMING_DIR="$DEPLOY_ROOT/.incoming"
readonly CURRENT_LINK="$DEPLOY_ROOT/current"
readonly STATE_FILE="$DEPLOY_ROOT/.deployed-revision"
readonly LOCK_FILE="$DEPLOY_ROOT/.deploy.lock"
readonly RELEASE_BASE_URL="${RELEASE_BASE_URL:-https://github.com/runzhliu/aik8s/releases/download/site-production}"

work_dir=""

log() {
  printf '[aik8s-pull-deploy] %s\n' "$*"
}

cleanup() {
  if [[ -n "$work_dir" && "$work_dir" == "$INCOMING_DIR/"* ]]; then
    rm -rf -- "$work_dir"
  fi
}

download() {
  local asset="$1"
  local destination="$2"
  local revision="$3"
  local url="$RELEASE_BASE_URL/$asset?revision=$revision"

  # For large tarballs, try 8-way parallel HTTP Range download via python3 stdlib first
  # (bypasses single-TCP throttling on GitHub Release CDN); fall back to resumable curl -C -.
  if [[ "$asset" == *.tar.gz ]] && command -v python3 >/dev/null 2>&1; then
    if python3 - "$url" "$destination" <<'PY'
import concurrent.futures, os, sys, urllib.request

url, dst = sys.argv[1], sys.argv[2]
req = urllib.request.Request(url, method="HEAD", headers={"Cache-Control": "no-cache", "User-Agent": "aik8s-pull-deploy/2"})
with urllib.request.urlopen(req, timeout=30) as r:
    final_url = r.geturl()
    size = int(r.headers.get("Content-Length", "0"))
    ranges = r.headers.get("Accept-Ranges", "").lower()

if size < 10 * 1024 * 1024 or ranges != "bytes":
    sys.exit(2)

workers = 8
chunk = (size + workers - 1) // workers
parts = [(i, i * chunk, min(size - 1, (i + 1) * chunk - 1)) for i in range(workers) if i * chunk < size]

def fetch_part(spec):
    idx, start, end = spec
    part_path = f"{dst}.part{idx}"
    expected = end - start + 1
    for attempt in range(6):
        cur = os.path.getsize(part_path) if os.path.exists(part_path) else 0
        if cur == expected:
            return part_path
        if cur > expected:
            os.remove(part_path)
            cur = 0
        r = urllib.request.Request(
            final_url,
            headers={"Range": f"bytes={start + cur}-{end}", "User-Agent": "aik8s-pull-deploy/2"},
        )
        try:
            with urllib.request.urlopen(r, timeout=60) as resp, open(part_path, "ab") as out:
                while True:
                    buf = resp.read(256 * 1024)
                    if not buf:
                        break
                    out.write(buf)
        except Exception:
            if attempt == 5:
                raise
    if os.path.getsize(part_path) != expected:
        raise RuntimeError(f"part {idx} incomplete")
    return part_path

try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        part_paths = list(ex.map(fetch_part, parts))
    with open(dst, "wb") as out:
        for pp in part_paths:
            with open(pp, "rb") as inp:
                while True:
                    buf = inp.read(1024 * 1024)
                    if not buf:
                        break
                    out.write(buf)
            os.remove(pp)
except Exception as e:
    print(f"[aik8s-pull-deploy] parallel range download failed ({e}), falling back to curl", file=sys.stderr)
    for i in range(workers):
        p = f"{dst}.part{i}"
        if os.path.exists(p):
            os.remove(p)
    sys.exit(1)
PY
    then
      return 0
    fi
  fi

  local attempt
  for attempt in 1 2 3 4 5 6; do
    if curl --fail --silent --show-error --location --http1.1 \
      --connect-timeout 15 --speed-time 60 --speed-limit 10240 --max-time 1800 \
      --header 'Cache-Control: no-cache' \
      -C - --output "$destination" \
      "$url"; then
      return 0
    fi
    log "download retry $attempt for $asset"
    sleep 3
  done
  return 1
}

prune_old_releases() {
  local keep="${KEEP_RELEASES:-5}"
  local active_name
  active_name="$(basename "$(readlink "$CURRENT_LINK" 2>/dev/null || true)")"
  local idx=0
  local dir name
  while IFS= read -r dir; do
    [[ -n "$dir" ]] || continue
    name="$(basename "$dir")"
    if [[ "$name" == "$active_name" ]]; then
      continue
    fi
    idx=$((idx + 1))
    if (( idx >= keep )); then
      rm -rf -- "$dir" 2>/dev/null || log "warning: unable to prune $dir"
    fi
  done < <(find "$RELEASES_DIR" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn | awk '{print $2}')
}

health_check() {
  curl --fail --silent --show-error \
    --connect-timeout 5 --max-time 20 --retry 5 --retry-delay 1 \
    --resolve aik8s.run:443:127.0.0.1 \
    --output /dev/null \
    https://aik8s.run/
}

validate_archive_paths() {
  local archive="$1"
  local entry part
  local -a parts

  while IFS= read -r entry; do
    if [[ "$entry" == /* ]]; then
      log "refusing archive with absolute path: $entry"
      return 1
    fi
    IFS='/' read -r -a parts <<< "$entry"
    for part in "${parts[@]}"; do
      if [[ "$part" == ".." ]]; then
        log "refusing archive with parent traversal: $entry"
        return 1
      fi
    done
  done < <(tar --list --gzip --file "$archive")
}

mkdir -p "$RELEASES_DIR" "$INCOMING_DIR"
exec 9>"$LOCK_FILE"
if ! flock --nonblock 9; then
  log "another deployment is running; exiting"
  exit 0
fi

remote_revision="$(curl --fail --silent --show-error --location \
  --connect-timeout 10 --max-time 30 --retry 3 --retry-delay 2 \
  --header 'Cache-Control: no-cache' \
  "$RELEASE_BASE_URL/revision.txt?poll=$(date +%s)" | tr -d '[:space:]')"

if [[ ! "$remote_revision" =~ ^[0-9a-f]{40}$ ]]; then
  log "invalid remote revision: $remote_revision"
  exit 1
fi

deployed_revision=""
if [[ -f "$STATE_FILE" ]]; then
  deployed_revision="$(tr -d '[:space:]' < "$STATE_FILE")"
fi
if [[ "$remote_revision" == "$deployed_revision" ]]; then
  log "revision $remote_revision is already active"
  exit 0
fi

work_dir="$(mktemp --directory "$INCOMING_DIR/$remote_revision.XXXXXX")"
trap cleanup EXIT

archive="$work_dir/aik8s-site.tar.gz"
checksum_file="$work_dir/aik8s-site.tar.gz.sha256"
manifest="$work_dir/manifest.json"

log "downloading revision $remote_revision"
download aik8s-site.tar.gz "$archive" "$remote_revision"
download aik8s-site.tar.gz.sha256 "$checksum_file" "$remote_revision"
download manifest.json "$manifest" "$remote_revision"

expected_checksum="$(awk 'NR == 1 {print $1}' "$checksum_file")"
if [[ ! "$expected_checksum" =~ ^[0-9a-f]{64}$ ]]; then
  log "invalid checksum file"
  exit 1
fi
actual_checksum="$(sha256sum "$archive" | awk '{print $1}')"
if [[ "$actual_checksum" != "$expected_checksum" ]]; then
  log "checksum mismatch for revision $remote_revision"
  exit 1
fi
if ! grep -Fq "\"revision\":\"$remote_revision\"" <(tr -d '[:space:]' < "$manifest"); then
  log "manifest revision does not match $remote_revision"
  exit 1
fi
if ! grep -Fq "\"sha256\":\"$expected_checksum\"" <(tr -d '[:space:]' < "$manifest"); then
  log "manifest checksum does not match the checksum asset"
  exit 1
fi

validate_archive_paths "$archive"

release_dir="$RELEASES_DIR/$remote_revision"
if [[ ! -d "$release_dir" ]]; then
  staged_dir="$work_dir/site"
  mkdir "$staged_dir"
  tar --extract --gzip --file "$archive" --directory "$staged_dir" \
    --no-same-owner --no-same-permissions
  if [[ ! -s "$staged_dir/index.html" ]]; then
    log "artifact does not contain a non-empty index.html"
    exit 1
  fi
  mv "$staged_dir" "$release_dir"
elif [[ ! -s "$release_dir/index.html" ]]; then
  log "existing release directory is incomplete: $release_dir"
  exit 1
fi

previous_target="$(readlink "$CURRENT_LINK" 2>/dev/null || true)"
next_link="$DEPLOY_ROOT/.current-next"
ln --symbolic --force --no-dereference "$release_dir" "$next_link"
mv --force --no-target-directory "$next_link" "$CURRENT_LINK"

if ! health_check; then
  log "health check failed; rolling back"
  if [[ -n "$previous_target" ]]; then
    ln --symbolic --force --no-dereference "$previous_target" "$next_link"
    mv --force --no-target-directory "$next_link" "$CURRENT_LINK"
    health_check || log "rollback completed, but the previous release is unhealthy"
  fi
  exit 1
fi

state_tmp="$DEPLOY_ROOT/.deployed-revision.next"
printf '%s\n' "$remote_revision" > "$state_tmp"
mv --force "$state_tmp" "$STATE_FILE"
prune_old_releases
log "activated revision $remote_revision"
