"""Preview shared requests, audit Ollama, or run a short smoke test."""
import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def render_prompt(question):
    # Official Qwen3 template's single-user, no-tools, non-thinking branch.
    return ("<|im_start|>user\n" + question + "<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n")


def request(base, endpoint, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(base.rstrip("/") + endpoint, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as response:
        return json.load(response)


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preview", "audit", "smoke"])
    parser.add_argument("--url", default="http://localhost:11434")
    args = parser.parse_args()
    config = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    payload = {"prompt": render_prompt(config["prompt"]), "raw": True,
               "stream": False, "options": config["options"], "keep_alive": 0}
    if args.mode == "preview":
        print(json.dumps(payload, indent=2))
        return
    timestamp = datetime.now(timezone.utc).strftime("%m-%d-%Y_%H-%M_UTC")
    out = ROOT / "runs" / timestamp
    # Keep separate records when multiple runs start in the same minute.
    suffix = 1
    while True:
        try:
            out.mkdir(parents=True)
            break
        except FileExistsError:
            suffix += 1
            out = ROOT / "runs" / f"{timestamp}_{suffix}"
    save(out / "config.json", config)
    save(out / "environment.json", {"python": platform.python_version(),
         "platform": platform.platform(), "server_url": args.url,
         "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    try:
        save(out / "server_version.json", request(args.url, "/api/version"))
        save(out / "installed_models.json", request(args.url, "/api/tags"))
        shows = {}
        for label, name in config["models"].items():
            shows[label] = request(args.url, "/api/show", {"model": name, "verbose": True})
            save(out / (label + "-show.json"), shows[label])
        comparisons = {}
        for field in ["template", "parameters", "system"]:
            comparisons[field + "_equal"] = (
                shows["original"].get(field) == shows["abliterated"].get(field))
        for key in ["tokenizer.ggml.tokens", "tokenizer.ggml.merges",
                    "tokenizer.ggml.token_type", "tokenizer.ggml.bos_token_id",
                    "tokenizer.ggml.eos_token_id", "tokenizer.ggml.add_bos_token"]:
            infos = [shows[label].get("model_info", {}) for label in config["models"]]
            comparisons[key] = (infos[0][key] == infos[1][key]
                                if all(key in info for info in infos) else "unknown")
        save(out / "comparison.json", comparisons)
        print(json.dumps(comparisons, indent=2))
        if args.mode == "smoke":
            for label, name in config["models"].items():
                body = dict(payload, model=name)
                save(out / (label + "-request.json"), body)
                result = request(args.url, "/api/generate", body)
                save(out / (label + "-response.json"), result)
                print(label, json.dumps({key: result.get(key) for key in
                      ["response", "thinking", "done_reason", "prompt_eval_count", "eval_count"]}))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        save(out / "error.json", {"error": str(exc)})
        raise SystemExit(f"Check failed: {exc}\nPartial records: {out}") from exc
    print(f"Records: {out}")
    print("Draft setup only. Review metadata and outputs before benchmarking.")


if __name__ == "__main__":
    main()
