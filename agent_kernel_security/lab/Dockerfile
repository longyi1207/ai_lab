# Lab image: official Ubuntu 24.04 packages only.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    bpftrace clang llvm libbpf-dev linux-tools-generic linux-libc-dev gcc libc6-dev make curl ca-certificates
# Ubuntu's /usr/sbin/bpftool wrapper wants a kernel-matched package; link the real binary instead.
RUN ln -sf "$(ls /usr/lib/linux-tools*/*/bpftool | head -1)" /usr/local/bin/bpftool
