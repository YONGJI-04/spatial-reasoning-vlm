# Spatial Reasoning VLM

**VLM(Vision Language Model)의 공간 추론(Spatial Reasoning) 능력을 평가하는 벤치마크 및 분석 API**

Claude Vision이 이미지 내 객체들의 방향, 거리, 포함 관계, 깊이를 얼마나 정확하게 파악하는지 테스트합니다.

---

## 프로젝트 개요

Spatial Reasoning은 AI 모델이 이미지에서 공간적 관계를 이해하는 능력입니다.

- "고양이가 강아지의 **왼쪽**에 있다"
- "컵이 테이블 **위에** 있다"
- "사람이 건물 **앞에** 있다"

이 프로젝트는 Claude Vision의 공간 추론 능력을 6가지 태스크로 체계적으로 평가하고, 정답(Ground Truth)과 비교하여 정확도를 측정합니다.

---

## 아키텍처

```
이미지 입력
      ↓
  태스크 선택
  (direction / distance / containment / count / depth / comprehensive)
      ↓
  [ Claude Vision API ]
  claude-sonnet-4-6
  공간 관계 추론
      ↓
  JSON 구조화 결과 반환
      ↓
  (선택) Ground Truth와 정확도 비교
```

---

## 평가 태스크

| 태스크 | 설명 | 예시 |
|--------|------|------|
| `direction` | 방향 관계 | A is left_of B |
| `distance` | 상대적 거리 | A is close to B |
| `containment` | 포함 관계 | A is inside B |
| `count` | 객체 수 카운팅 | 고양이: 3마리 (top-left, center, right) |
| `depth` | 원근감 / 깊이 순서 | A: foreground, B: background |
| `comprehensive` | 종합 공간 분석 | 전체 장면 레이아웃 + 모든 관계 |

---

## 사용 기술 스택

| 기술 | 역할 |
|------|------|
| **Claude Vision** (claude-sonnet-4-6) | 공간 추론 분석 |
| **FastAPI** | REST API 서버 |
| **Pydantic** | JSON 스키마 검증 |

---

## API 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| `GET` | `/` | 서버 상태 확인 |
| `GET` | `/tasks` | 지원 태스크 목록 |
| `POST` | `/analyze` | 이미지 공간 추론 분석 |
| `POST` | `/benchmark` | Ground Truth와 정확도 비교 |
| `GET` | `/docs` | Swagger UI |

---

## 사용 예시

### 공간 관계 분석

```bash
curl -X POST "http://localhost:8000/analyze?task=direction&language=ko" \
  -F "file=@scene.jpg"
```

**응답:**
```json
{
  "task": "direction",
  "task_description": "객체 간 방향 관계 (left/right/above/below)",
  "result": {
    "relations": [
      {"object_a": "고양이", "relation": "left", "object_b": "강아지"},
      {"object_a": "컵", "relation": "above", "object_b": "테이블"}
    ],
    "confidence": 0.92
  }
}
```

### 정확도 벤치마크

```bash
curl -X POST "http://localhost:8000/benchmark" \
  -F "file=@scene.jpg" \
  -G --data-urlencode 'ground_truth=[{"subject":"고양이","relation":"left_of","object":"강아지"}]'
```

**응답:**
```json
{
  "accuracy": 0.857,
  "correct": 6,
  "total": 7,
  "predicted": { ... },
  "ground_truth": [ ... ]
}
```

---

## 실행 방법

```bash
cp .env.example .env
# .env에 ANTHROPIC_API_KEY 입력

pip install -r requirements.txt
cd app && uvicorn main:app --host 0.0.0.0 --port 8004
```

---

## 환경 변수

| 변수 | 설명 |
|------|------|
| `ANTHROPIC_API_KEY` | Claude API 키 |

---

## Spatial Reasoning이란?

공간 추론은 VLM 평가의 핵심 벤치마크 중 하나입니다. 대표적인 벤치마크:

- **VSR (Visual Spatial Reasoning)** — 공간 관계 텍스트-이미지 매칭
- **GQA** — 장면 그래프 기반 시각 질의응답
- **SpatialBench** — 3D 공간 이해 평가

이 프로젝트는 Claude Vision을 활용하여 이러한 공간 추론 태스크를 API 형태로 구현합니다.
