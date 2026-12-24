#!/usr/bin/env bash
# Downloads the pmtiles CLI for this machine and cuts Bangladesh out of the latest Protomaps daily build.
# The human runs this once, WITH INTERNET. The result (deploy/br/maps/bangladesh.pmtiles, ~150-300 MB) is git-ignored.
#
#   deploy/br/maps/fetch.sh                      # latest daily build
#   PROTOMAPS_URL=https://build.protomaps.com/20260101.pmtiles deploy/br/maps/fetch.sh
#   PMTILES_VERSION=1.28.0 deploy/br/maps/fetch.sh   # another CLI release
#
# Sources: daily builds https://maps.protomaps.com/builds/ (files at https://build.protomaps.com/YYYYMMDD.pmtiles),
# CLI https://github.com/protomaps/go-pmtiles/releases. Map data is OpenStreetMap, ODbL: keep the attribution.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HERE/bin"
OUT="${OUT:-$HERE/bangladesh.pmtiles}"
BBOX="${BBOX:-88.0,20.5,92.8,26.7}"
MAXZOOM="${MAXZOOM:-14}"
PMTILES_VERSION="${PMTILES_VERSION:-1.28.0}"

os="$(uname -s)"; arch="$(uname -m)"
case "$os" in Linux) os=Linux ;; Darwin) os=Darwin ;; *) echo "unsupported OS: $os (use WSL or copy the file)"; exit 1 ;; esac
case "$arch" in x86_64|amd64) arch=x86_64 ;; arm64|aarch64) arch=arm64 ;; *) echo "unsupported CPU: $arch"; exit 1 ;; esac

mkdir -p "$BIN"
if [ ! -x "$BIN/pmtiles" ]; then
  if [ "$os" = Darwin ]; then  # macOS releases are zip files named with a hyphen
    asset="go-pmtiles-${PMTILES_VERSION}_${os}_${arch}.zip"
  else
    asset="go-pmtiles_${PMTILES_VERSION}_${os}_${arch}.tar.gz"
  fi
  echo "Downloading pmtiles $PMTILES_VERSION ($os/$arch)..."
  curl -fsSL "https://github.com/protomaps/go-pmtiles/releases/download/v${PMTILES_VERSION}/${asset}" -o "$BIN/$asset"
  case "$asset" in *.zip) unzip -oq "$BIN/$asset" pmtiles -d "$BIN" ;; *) tar -xzf "$BIN/$asset" -C "$BIN" pmtiles ;; esac
  rm -f "$BIN/$asset"
  chmod +x "$BIN/pmtiles"
  # Checksum of the extracted binary (go-pmtiles publishes no checksum file for this release). Pinned for the default
  # version on Linux x86_64 (taken from the first real run, 2026-12-25); set PMTILES_SHA256 for another CLI release,
  # or PMTILES_SHA256=skip to skip the check.
  pinned=""
  [ "$PMTILES_VERSION/$os/$arch" = "1.28.0/Linux/x86_64" ] && pinned="7d5bbaa5b8545897a5cb71e64ad5113eeeaef72b219c67c6ebb6b77f411d7af8"
  want="${PMTILES_SHA256:-$pinned}"
  if [ "$want" != "skip" ] && [ -n "$want" ]; then
    got="$(sha256sum "$BIN/pmtiles" 2>/dev/null | cut -d' ' -f1 || shasum -a 256 "$BIN/pmtiles" | cut -d' ' -f1)"
    [ "$got" = "$want" ] || { echo "pmtiles checksum differs (got $got); not using it. Set PMTILES_SHA256 if you trust this release."; rm -f "$BIN/pmtiles"; exit 1; }
  fi
fi

if [ -z "${PROTOMAPS_URL:-}" ]; then
  # builds.json lists the daily builds; the newest key is the last one.
  latest="$(curl -fsSL https://build-metadata.protomaps.dev/builds.json | grep -o '"key": *"[0-9]*\.pmtiles"' | tail -1 | grep -o '[0-9]*\.pmtiles')" || true
  [ -n "$latest" ] || { echo "Could not find the latest build. Set PROTOMAPS_URL=https://build.protomaps.com/YYYYMMDD.pmtiles"; exit 1; }
  PROTOMAPS_URL="https://build.protomaps.com/$latest"
fi

echo "Extracting $BBOX (maxzoom $MAXZOOM) from $PROTOMAPS_URL ..."
"$BIN/pmtiles" extract "$PROTOMAPS_URL" "$OUT" --bbox="$BBOX" --maxzoom="$MAXZOOM"
echo "Done: $OUT ($(du -h "$OUT" | cut -f1))"
echo "Nginx serves it at /maps/bangladesh.pmtiles (see deploy/br/nginx/maps.conf, docs/DEPLOY.md)."
