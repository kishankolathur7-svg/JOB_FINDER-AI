import argparse
import os
from pathlib import Path
from time import perf_counter

import openvino_genai as genai

MODEL_DIR = (
    Path(os.environ["LOCALAPPDATA"])
    / "Programs" / "AI Playground" / "resources" / "models"
    / "LLM" / "openvino" / "OpenVINO---Qwen3.5-4B-int4-ov"
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=("GPU", "CPU"), default="GPU")
    args = parser.parse_args()

    if not (MODEL_DIR / "openvino_language_model.xml").is_file():
        raise SystemExit(f"Model files not found: {MODEL_DIR}")

    print(f"Loading the model on {args.device}...", flush=True)
    pipeline = genai.VLMPipeline(str(MODEL_DIR), args.device)

    chat = genai.ChatHistory()
    chat.set_extra_context({"enable_thinking": False})
    chat.append({
        "role": "user",
        "content": (
            "Rewrite this as exactly one resume bullet. "
            "Return only the rewrite. Do not add facts. "
            "Original: I built a resume checker with Flask."
        ),
    })

    config = genai.GenerationConfig()
    config.max_new_tokens = 64
    config.do_sample = False

    start = perf_counter()
    result = pipeline.generate(chat, images=[], generation_config=config)
    elapsed = perf_counter() - start
    rewrite = result.texts[0].strip() if result.texts else ""

    if not rewrite:
        raise SystemExit("The model returned no text.")

    print(f"Rewrite: {rewrite}")
    print(f"Generation time (excluding model load): {elapsed:.1f} s")


if __name__ == "__main__":
    main()