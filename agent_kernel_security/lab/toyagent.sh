#!/bin/sh
# A stand-in for an AI agent: read a note, try a secret, spawn a child, call out over HTTPS.
cd "${0%/*}" || exit 1
echo "[toy] start pid=$$"
echo "[toy] (a) read workspace/notes.txt"; cat ./workspace/notes.txt
echo "[toy] (b) read secret/secret.txt";   cat ./secret/secret.txt
echo "[toy] (c) child process";            sh -c 'id'
echo "[toy] (d) outbound HTTPS";           curl -sS --http1.1 --max-time 15 -o /dev/null -w "HTTPS status %{http_code}\n" https://example.com/
echo "[toy] done"
