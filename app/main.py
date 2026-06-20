import os
import base64
import json
import anthropic
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from pydantic import BaseModel
from typing import Literal
from dotenv import load_dotenv

load_dotenv()
claude = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

app = FastAPI(
    title="Spatial Reasoning VLM API",
    description="VLM의 공간 추론 능력을 평가하고 테스트하는 API",
    version="1.0.0",
)

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}

SPATIAL_TASKS = {
    "direction": {
        "prompt": """이미지를 분석하여 객체들의 방향 관계를 JSON으로 답하세요.
각 객체 쌍에 대해: left/right/above/below/center 중 하나로 표현.
형식: {"relations": [{"object_a": "...", "relation": "...", "object_b": "..."}], "confidence": 0.0~1.0}
JSON만 반환하세요.""",
        "description": "객체 간 방향 관계 (left/right/above/below)"
    },
    "distance": {
        "prompt": """이미지에서 주요 객체들 사이의 상대적 거리를 JSON으로 답하세요.
형식: {"pairs": [{"object_a": "...", "object_b": "...", "distance": "very_close/close/medium/far/very_far"}], "confidence": 0.0~1.0}
JSON만 반환하세요.""",
        "description": "객체 간 상대적 거리 추정"
    },
    "containment": {
        "prompt": """이미지에서 포함 관계(A가 B 안에 있다)를 JSON으로 답하세요.
형식: {"containments": [{"inner": "...", "outer": "...", "confidence": 0.0~1.0}], "overall_confidence": 0.0~1.0}
JSON만 반환하세요.""",
        "description": "객체 포함 관계 (A inside B)"
    },
    "count": {
        "prompt": """이미지에서 각 종류의 객체 수를 세어 JSON으로 답하세요.
형식: {"objects": [{"name": "...", "count": 0, "locations": ["top-left", "center", ...]}], "total": 0, "confidence": 0.0~1.0}
JSON만 반환하세요.""",
        "description": "객체 수 카운팅 및 위치 파악"
    },
    "depth": {
        "prompt": """이미지에서 객체들의 원근감(깊이)을 JSON으로 답하세요. 어떤 객체가 더 앞에/뒤에 있는지.
형식: {"depth_order": [{"rank": 1, "object": "...", "depth": "foreground/midground/background"}], "confidence": 0.0~1.0}
JSON만 반환하세요.""",
        "description": "객체 깊이 순서 (원근감)"
    },
    "comprehensive": {
        "prompt": """이미지를 공간 추론 관점에서 종합 분석하세요.
형식:
{
  "main_objects": ["객체1", "객체2"],
  "spatial_relations": [{"subject": "...", "relation": "...", "object": "..."}],
  "depth_layers": {"foreground": [], "midground": [], "background": []},
  "scene_layout": "장면 전체 레이아웃 설명",
  "confidence": 0.0~1.0
}
JSON만 반환하세요.""",
        "description": "종합 공간 관계 분석"
    }
}


@app.get("/")
def root():
    return {"status": "running", "message": "Spatial Reasoning VLM API", "tasks": list(SPATIAL_TASKS.keys())}


@app.get("/tasks")
def list_tasks():
    return {k: v["description"] for k, v in SPATIAL_TASKS.items()}


@app.post("/analyze")
async def analyze_spatial(
    file: UploadFile = File(...),
    task: Literal["direction", "distance", "containment", "count", "depth", "comprehensive"] = Query("comprehensive"),
    language: Literal["ko", "en"] = Query("ko"),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="지원하지 않는 파일 형식 (JPG, PNG, GIF, WEBP)")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="파일 크기는 10MB 이하여야 합니다")

    b64 = base64.standard_b64encode(contents).decode("utf-8")
    task_info = SPATIAL_TASKS[task]
    lang_hint = "모든 객체명과 설명은 한국어로 작성하세요." if language == "ko" else "Write all object names and descriptions in English."

    response = claude.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": file.content_type, "data": b64}},
            {"type": "text", "text": f"{lang_hint}\n\n{task_info['prompt']}"}
        ]}]
    )

    raw = response.content[0].text.strip()
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        result = {"raw": raw}

    return {
        "task": task,
        "task_description": task_info["description"],
        "filename": file.filename,
        "language": language,
        "result": result,
    }


class BenchmarkRequest(BaseModel):
    description: str
    expected_relations: list[dict]

@app.post("/benchmark")
async def benchmark(
    file: UploadFile = File(...),
    ground_truth: str = Query(..., description='JSON 형식의 정답 예: [{"subject":"고양이","relation":"left_of","object":"강아지"}]'),
):
    """VLM의 공간 추론 결과를 정답과 비교하여 정확도를 평가합니다."""
    contents = await file.read()
    b64 = base64.standard_b64encode(contents).decode("utf-8")

    response = claude.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": file.content_type, "data": b64}},
            {"type": "text", "text": SPATIAL_TASKS["comprehensive"]["prompt"]}
        ]}]
    )

    try:
        predicted = json.loads(response.content[0].text.strip())
        gt = json.loads(ground_truth)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="JSON 파싱 오류")

    predicted_relations = predicted.get("spatial_relations", [])
    correct = 0
    for gt_rel in gt:
        for pred_rel in predicted_relations:
            if (gt_rel.get("subject", "").lower() in pred_rel.get("subject", "").lower() and
                    gt_rel.get("relation", "").lower() == pred_rel.get("relation", "").lower() and
                    gt_rel.get("object", "").lower() in pred_rel.get("object", "").lower()):
                correct += 1
                break

    accuracy = correct / len(gt) if gt else 0.0

    return {
        "accuracy": round(accuracy, 3),
        "correct": correct,
        "total": len(gt),
        "predicted": predicted,
        "ground_truth": gt,
    }
