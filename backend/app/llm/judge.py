import json
from pathlib import Path
from app.llm.ollama_client import OllamaClient


async def judge(item: dict, answer: dict) -> dict:
    prompt = Path(__file__).with_name("prompts").joinpath("judge.md").read_text()
    raw, _ = await OllamaClient().complete(
        prompt,
        {
            "reference": item["reference_answer"],
            "facts": item.get("required_facts", []),
            "answer": answer["answer"],
            "evidence": answer["citations"],
        },
        json_mode=True,
    )
    verdict = json.loads(raw)
    if any(verdict.get(k) not in [0, 1] for k in ["faithfulness", "correctness"]):
        raise ValueError("Invalid judge response")
    return {k: verdict[k] for k in ["faithfulness", "correctness"]}
