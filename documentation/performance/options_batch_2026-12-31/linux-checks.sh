#!/bin/sh
set -eu
export DEBIAN_FRONTEND=noninteractive CXX=clang++ CC=clang OPENBLAS_NUM_THREADS=1
apt-get update -qq
apt-get install -y -qq --no-install-recommends clang libclang-rt-dev > /evidence/linux-packages.log 2>&1
/tools/bin/uv pip install --python /runtime/bin/python 'pytest==9.1.1' 'psutil==7.2.2' > /evidence/linux-python-packages.log 2>&1
/runtime/bin/python /source/documentation/performance/options_batch_2026-12-31/benchmark.py build --source /source/src/gambit/cpp/options --output /evidence/linux-sanitized --sanitize > /evidence/linux-sanitized-build.log 2>&1
asan_runtime=$(clang++ -print-file-name=libclang_rt.asan-x86_64.so)
LD_PRELOAD="$asan_runtime" ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 GAMBIT_SANITIZER_RUN=1 /runtime/bin/python /evidence/linux-tests.py > /evidence/linux-sanitized-tests.log 2>&1
clang++ -std=c++11 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -I /source/src/gambit/cpp/options /source/tests/native_options_numeric_probe.cpp /source/src/gambit/cpp/options/options.cpp /source/src/gambit/cpp/lets_be_rational/*.cpp -o /evidence/linux-numeric-probe > /evidence/linux-numeric-build.log 2>&1
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 /evidence/linux-numeric-probe > /evidence/linux-numeric-probe.log 2>&1
