#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sources=${ATLAS_REPLAY_SOURCES:-"$work/sources"}
repo=https://github.com/alessandrocastagna11/atlas-top10-forward.git

checkout() {
    local destination=$1 branch=$2
    shift 2
    git clone --quiet --filter=blob:none --single-branch --no-checkout \
        --branch "$branch" "$repo" "$sources/$destination"
    git -C "$sources/$destination" sparse-checkout set "$@"
    git -C "$sources/$destination" checkout --quiet --detach "origin/$branch"
}

if [[ ! -v ATLAS_REPLAY_SOURCES ]]; then
    mkdir -p "$sources"
    checkout confidence_source atlas-v4-confidence70-live-paper strict_shadow/live_v4 strict_shadow/v4_exact_source
    checkout top5 atlas-top5-mom10-live-paper challenger_top5
    checkout alpha atlas-global-alpha-v2-live-paper alpha_v2_live research/global_predictive_alpha_v2
fi

output="$work/output"
mkdir "$output"
if [[ -f latest.json ]]; then
    cp latest.json "$output/latest.json"
fi
export OPENBLAS_NUM_THREADS=1
export MPLCONFIGDIR="$work/matplotlib"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$work/uv-cache}"
export UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-$work/python}"
if [[ -v ATLAS_REPLAY_TOP5_PYTHON ]]; then
    top5=("$ATLAS_REPLAY_TOP5_PYTHON")
else
    top5=(uv run --no-project --python 3.12 --with-requirements
        "$sources/confidence_source/strict_shadow/v4_exact_source/requirements-live.txt" python)
fi
if [[ -v ATLAS_REPLAY_ALPHA_PYTHON ]]; then
    alpha=("$ATLAS_REPLAY_ALPHA_PYTHON")
else
    alpha=(uv run --no-project --python 3.13 --with-requirements
        "$sources/alpha/research/global_predictive_alpha_v2/live-requirements.txt" python)
fi
partial=0
for step in alpha top5 mirrors; do
    case "$step" in
        alpha) interpreter=("${alpha[@]}");;
        top5) interpreter=("${top5[@]}");;
        mirrors) interpreter=(python3);;
    esac
    if ! "${interpreter[@]}" replay.py "$step" --sources "$sources" --output "$output"; then
        partial=2
        printf '%s: aggiornamento incompleto, conservo la serie pubblicata se disponibile.\n' "$step" >&2
    fi
done
python3 replay.py publish --output "$output"
if ! cmp -s "$output/latest.json" latest.json; then
    cp "$output/latest.json" "$work/latest.json"
    install -m 644 "$work/latest.json" latest.json.tmp
    mv latest.json.tmp latest.json
    printf 'Confronto aggiornato.\n'
else
    printf 'Nessuna nuova valorizzazione od operazione da pubblicare.\n'
fi
exit "$partial"
