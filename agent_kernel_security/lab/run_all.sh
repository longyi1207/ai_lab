#!/bin/sh
# Rerun every lab. Needs a running Docker Desktop (Linux VM with BPF-LSM, BTF, Landlock).
set -u
LAB=$(cd "$(dirname "$0")" && pwd)
IMG=akl-lab:24.04
docker build -q -t $IMG - < "$LAB/Dockerfile" || exit 1

priv() { docker run --rm --name "akl-$1" --privileged --pid=host -v "$LAB:/lab" $IMG sh "/lab/$2"; }
run() {  # run <output file> <command...>
  out="$LAB/$1"; shift
  start=$(date +%s)
  "$@" > "$out" 2>&1; rc=$?
  cat "$out"
  echo "== $(basename "$out"): exit $rc, $(($(date +%s) - start))s" | tee -a "$LAB/timings.txt"
}
: > "$LAB/timings.txt"
run 00_kernel_probe.txt priv probe 00_probe.sh
run lab1_output.txt priv lab1 lab1.sh
run lab2_output.txt priv lab2 lab2.sh
# Lab 3 is deliberately NOT privileged: non-root, no capabilities.
run lab3_output.txt docker run --rm --name akl-lab3 --user 1000:1000 --cap-drop ALL \
    --security-opt no-new-privileges -v "$LAB:/lab" $IMG sh /lab/lab3.sh
run lab4_output.txt priv lab4 lab4.sh
