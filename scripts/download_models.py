"""Download llama.cpp and the models into models/. Needs the internet, once.

Run with: python scripts/download_models.py
Files that are already there are skipped, so it is safe to run again.
"""

import platform
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

MODELS = Path(__file__).parent.parent / "models"
HF = "https://huggingface.co"

LLAMA_BUILD = "b13665"  # LFM3 needs b11960 or newer
LLAMA_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_BUILD}/llama-{LLAMA_BUILD}-bin-"
LLAMA_ASSETS = {
    ("Linux", "x86_64"): "ubuntu-x64.tar.gz",
    ("Linux", "aarch64"): "ubuntu-arm64.tar.gz",
    ("Darwin", "arm64"): "macos-arm64.tar.gz",
    ("Windows", "AMD64"): "win-cpu-x64.zip",
    ("Windows", "ARM64"): "win-cpu-arm64.zip",
}

# The newer quantized_26_11_07 files fail with moonshine-voice 0.1.6 ("Missing Input: cache").
MOONSHINE = f"{HF}/moonshine-ai/moonshine-voice-assets/resolve/main/model/small-streaming-en/quantized_26_08_21"
MOONSHINE_FILES = ["adapter.ort", "cross_kv.ort", "decoder_kv.ort", "encoder.ort", "frontend.model.ort",
                   "frontend.weights.ort", "streaming_config.json", "tokenizer.bin"]
VOICE = f"{HF}/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx"

FILES = {
    "LFM3-1.7B-QAD-Q4_0.gguf": f"{HF}/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-QAD-Q4_0.gguf",
    "LFM3-Audio-2B-Q4_0.gguf": f"{HF}/LiquidAI/LFM3-Audio-2B-GGUF/resolve/main/LFM3-Audio-2B-Q4_0.gguf",
    "mmproj-LFM3-Audio-2B-Q4_0.gguf":
        f"{HF}/LiquidAI/LFM3-Audio-2B-GGUF/resolve/main/mmproj-LFM3-Audio-2B-Q4_0.gguf",
    "en_US-ljspeech-medium.onnx": VOICE,
    "en_US-ljspeech-medium.onnx.json": VOICE + ".json",
} | {f"moonshine-small-streaming-en/{name}": f"{MOONSHINE}/{name}" for name in MOONSHINE_FILES}


def download(url, path):
    if path.exists():
        print(f"have  {path.name}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")  # so a broken download is never mistaken for a file
    with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as file:
        size = int(response.headers.get("Content-Length", 0))
        print(f"get   {path.name} ({size / 1e6:.0f} MB)", flush=True)
        shutil.copyfileobj(response, file, 1024 * 1024)
    if size and part.stat().st_size != size:
        raise SystemExit(f"{path.name} is incomplete. Run the script again.")
    part.replace(path)


def download_llama():
    target = MODELS / "llama.cpp"
    if target.exists():
        print("have  llama.cpp")
        return
    asset = LLAMA_ASSETS.get((platform.system(), platform.machine()))
    if not asset:
        print("skip  llama.cpp: no ready-made build for this computer. Install it yourself and set"
              " llama.server in config.toml.")
        return
    archive = MODELS / f"llama-{asset}"
    unpacked = MODELS / "llama.cpp.part"
    download(LLAMA_URL + asset, archive)
    shutil.rmtree(unpacked, ignore_errors=True)
    if asset.endswith(".zip"):
        zipfile.ZipFile(archive).extractall(unpacked)
    else:
        with tarfile.open(archive) as tar:
            tar.extractall(unpacked, filter="data")
    # Some archives hold everything in one folder and some don't.
    server = next(path for path in unpacked.rglob("llama-server*") if path.stem == "llama-server")
    server.parent.rename(target)
    shutil.rmtree(unpacked, ignore_errors=True)
    archive.unlink()


if __name__ == "__main__":
    download_llama()
    for name, url in FILES.items():
        download(url, MODELS / name)
    print("Done. Everything is in", MODELS)
