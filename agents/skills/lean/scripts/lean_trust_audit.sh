#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/lean_trust_audit.sh [file-or-directory ...]

Scans Lean files for placeholders and trust-expanding features. This is a lexical audit aid, not a substitute for `lake env lean`, `lake build`, or `#print axioms`.
Includes hidden and ignored source files. Directory scans prune .git, .hg, .svn,
.lake, lake-packages, build, dist, vendor, third_party, third-party, and node_modules.
Other third-party layouts require selecting first-party file or directory targets.
Findings are printed for review; both findings and no matches exit 0. Scan errors exit nonzero.
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "$#" -eq 0 ]]; then
  set -- .
fi

# POSIX ERE boundaries work with both ripgrep and macOS/BSD grep; no GNU \b.
pattern='(^|[^[:alnum:]_])(sorry|sorryAx|admit|axiom|unsafe|partial|noncomputable|native_decide|bv_decide|bv_check|implemented_by|csimp|extern|debug\.skipKernelTC|Lean\.trustCompiler|Lean\.ofReduceBool|Lean\.ofReduceNat)([^[:alnum:]_]|$)|(^|[^[:alnum:]_])decide([[:space:]]+[+-][[:alnum:]_]+)*[[:space:]]+\+native([^[:alnum:]_]|$)|(^|[^[:alnum:]_])decide[[:space:]]*\([[:space:]]*config[[:space:]]*:=[[:space:]]*\{([^}]*[^[:alnum:]_])?native[[:space:]]*:=[[:space:]]*true([^[:alnum:]_]|$)'

dir_targets=()
file_targets=()
for target in "$@"; do
  if [[ ! -e "$target" && ! -L "$target" ]]; then
    printf 'lean_trust_audit.sh: %s: No such file or directory\n' "$target" >&2
    exit 2
  elif [[ -d "$target" ]]; then
    trimmed="${target%/}"
    base="${trimmed##*/}"
    case "$base" in
      .git|.hg|.svn|.lake|lake-packages|build|dist|vendor|third_party|third-party|node_modules)
        continue
        ;;
    esac
    dir_targets+=("$target")
  elif [[ "$target" == *.lean ]]; then
    file_targets+=("$target")
  fi
done

if [[ "${#dir_targets[@]}" -eq 0 && "${#file_targets[@]}" -eq 0 ]]; then
  exit 0
fi

if command -v rg >/dev/null 2>&1; then
  if [[ "${#file_targets[@]}" -gt 0 ]]; then
    status=0
    rg -nH -- "$pattern" "${file_targets[@]}" || status=$?
    if [[ "$status" -gt 1 ]]; then
      exit "$status"
    fi
  fi
  if [[ "${#dir_targets[@]}" -gt 0 ]]; then
    status=0
    rg -nH --hidden --no-ignore --glob '*.lean' --glob '!**/.lake/**' --glob '!**/lake-packages/**' --glob '!**/build/**' --glob '!**/{.git,.hg,.svn,dist,vendor,third_party,third-party,node_modules}/**' -- "$pattern" "${dir_targets[@]}" || status=$?
    if [[ "$status" -gt 1 ]]; then
      exit "$status"
    fi
  fi
else
  if [[ "${#file_targets[@]}" -gt 0 ]]; then
    status=0
    grep -nHE -- "$pattern" "${file_targets[@]}" || status=$?
    if [[ "$status" -gt 1 ]]; then
      exit "$status"
    fi
  fi
  if [[ "${#dir_targets[@]}" -gt 0 ]]; then
    find "${dir_targets[@]}" -type d \( -name .git -o -name .hg -o -name .svn \
      -o -name .lake -o -name lake-packages -o -name build -o -name dist \
      -o -name vendor -o -name third_party -o -name third-party -o -name node_modules \) \
      -prune -o -type f -name '*.lean' -print0 | while IFS= read -r -d '' file; do
        status=0
        grep -nHE -- "$pattern" "$file" || status=$?
        if [[ "$status" -gt 1 ]]; then
          exit "$status"
        fi
      done
  fi
fi
