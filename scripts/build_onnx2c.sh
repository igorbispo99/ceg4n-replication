#!/usr/bin/env bash
# Build onnx2c (needed by the ESBMC path) locally, without sudo or system packages.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
src="$root/.tools/src"; prefix="$root/.tools/protobuf-install"
mkdir -p "$src"; cd "$src"
[ -d protobuf ] || git clone --depth 1 --branch v21.12 https://github.com/protocolbuffers/protobuf.git protobuf
[ -d onnx2c ] || { git clone --recurse-submodules --shallow-submodules https://github.com/kraiskil/onnx2c.git onnx2c; git -C onnx2c checkout 271d0e55e2c1699226d9bb9876f2769cef65f446; git -C onnx2c submodule update --init --recursive --depth 1; }
cmake -S protobuf -B protobuf/build -DCMAKE_BUILD_TYPE=Release -Dprotobuf_BUILD_TESTS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$prefix"
cmake --build protobuf/build -j"$(nproc)" && cmake --install protobuf/build
export PATH="$prefix/bin:$PATH"
cmake -S onnx2c -B onnx2c/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$prefix" -DProtobuf_ROOT="$prefix"
cmake --build onnx2c/build --target onnx2c -j"$(nproc)"
install -D onnx2c/build/onnx2c "$root/.tools/bin/onnx2c"
sha256sum "$root/.tools/bin/onnx2c"
