#!/bin/bash
# Read Buildroot output on stdin and print a progress bar to stdout.
# Usage: make ... 2>&1 | tee build.log | build-progress.sh TOTAL_PACKAGES
# Every package announces itself once with ">>> name version Extracting", so
# counting those against the build order gives a progress figure. Packages
# without sources (virtual ones) never announce, so it stops a little short of
# 100 % and is only an estimate; the time left is extrapolated from the pace.
total=${1:-0}
start=$(date +%s)
done=0
shown=-1
fmt() { printf '%d:%02d' $(($1 / 60)) $(($1 % 60)); }
while IFS= read -r line; do
    case $line in
    *'>>> '*' Extracting'*) done=$((done + 1)) ;;
    *'>>> '*) ;;
    *) continue ;;
    esac
    percent=0
    [ "$total" -gt 0 ] && percent=$((done * 100 / total))
    [ "$percent" -le 99 ] || percent=99
    # Print every package line, but the bar only when the number changes.
    now=$(date +%s)
    elapsed=$((now - start))
    eta="?"
    [ "$done" -gt 3 ] && [ "$total" -gt "$done" ] &&
        eta=$(fmt $((elapsed * (total - done) / done)))
    filled=$((percent / 5))
    bar=$(printf '%*s' "$filled" '' | tr ' ' '#')$(printf '%*s' $((20 - filled)) '' | tr ' ' '-')
    if [ "$percent" != "$shown" ] || [[ $line == *' Extracting'* ]]; then
        printf '[%s] %3d%%  pakiet %d/%d  upłynęło %s  zostało ok. %s\n' \
            "$bar" "$percent" "$done" "$total" "$(fmt "$elapsed")" "$eta"
        shown=$percent
    fi
    printf '    %s\n' "${line#*>>> }"
done
printf 'Zakończono po %s (%d pakietów)\n' "$(fmt $(($(date +%s) - start)))" "$done"
