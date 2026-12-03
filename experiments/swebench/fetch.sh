#!/bin/sh
set -eu
case_dir=${1:?Usage: sh fetch.sh DIRECTORY}
mkdir -p "$case_dir"
curl -fsSL --retry 3 --retry-all-errors --max-time 120 --get https://datasets-server.huggingface.co/filter \
    --data-urlencode dataset=princeton-nlp/SWE-bench_Verified \
    --data-urlencode config=default --data-urlencode split=test \
    --data-urlencode "where=\"instance_id\"='sympy__sympy-15599'" -o "$case_dir/row.json"
curl -fsSL --retry 3 --retry-all-errors --max-time 120 \
    https://codeload.github.com/sympy/sympy/tar.gz/5e17a90c19f7eecfa10c1ab872648ae7e2131323 \
    -o "$case_dir/base.tar.gz"
dataset=https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories
instance=sympy__sympy-15599
curl -fsSL --retry 3 --retry-all-errors --max-time 120 \
    "$dataset/resolve/773748a7c1222e8a642a7059821498e14293562a/swebench_verified_raw/gpt-5-mini/$instance/$instance.traj.json" \
    -o "$case_dir/sample.traj.json"
