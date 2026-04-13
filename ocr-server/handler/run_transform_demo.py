from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from ocr_service.transforms import DocumentTransformer


def load_sample_payload(path: Path) -> dict:
    raw_text = path.read_text(encoding="utf-8")
    last_brace = raw_text.rfind("}")
    if last_brace == -1:
        raise ValueError(f"No JSON object found in {path}")
    return json.loads(raw_text[: last_brace + 1])


def main() -> None:
    sample_path = Path(__file__).with_name("result.json")
    payload = load_sample_payload(sample_path)
    transformer = DocumentTransformer()
    normalized_document, llm_view = transformer.transform(payload)

    output = {
        "normalizedDocument": normalized_document.model_dump(mode="json"),
        "llmView": llm_view.model_dump(mode="json"),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
