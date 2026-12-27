#!/bin/bash
# Run from a checkout on Apple Silicon. Windows cross-builds need only the models.
set -euo pipefail
cd "$(dirname "$0")/.."
engine=outputs/Notability/engine
mkdir -p "$engine" work/native
fetch() {
    local url="$1" file="$2" digest="$3"
    if [ ! -f "$file" ]; then
        curl -fLsS --retry 3 --proto '=https' --proto-redir '=https' -o "$file.partial" "$url"
        echo "$digest  $file.partial" | shasum -a 256 -c -
        mv "$file.partial" "$file"
    else
        echo "$digest  $file" | shasum -a 256 -c -
    fi
}
whisper=https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1
vad=https://huggingface.co/ggml-org/whisper-vad/resolve/9ffd54a1e1ee413ddf265af9913beaf518d1639b
fetch "$whisper/ggml-large-v3-turbo-q5_0.bin" "$engine/ggml-large-v3-turbo-q5_0.bin" 394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2
fetch "$whisper/ggml-large-v3-q5_0.bin" "$engine/ggml-large-v3-q5_0.bin" d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1
fetch "$vad/ggml-silero-v6.2.0.bin" "$engine/ggml-silero-v6.2.0.bin" 2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987
if [ "${1:-}" = "--models-only" ]; then exit 0; fi
fetch https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.9.6 work/native/whisper.tar.gz 7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445
tar -xzf work/native/whisper.tar.gz -C work/native
export MACOSX_DEPLOYMENT_TARGET=15.0
cmake -S work/native/whisper.cpp-1.9.6 -B work/native/build \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF \
    -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON \
    -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF \
    "-DCMAKE_C_FLAGS=-ffile-prefix-map=$PWD=." "-DCMAKE_CXX_FLAGS=-ffile-prefix-map=$PWD=."
cmake --build work/native/build --target whisper-cli --parallel 4
cp work/native/build/bin/whisper-cli "$engine/whisper-cli"
swiftc -O -module-cache-path work/native/swift-cache desktop/ocr.swift -o "$engine/pdf-ocr"
