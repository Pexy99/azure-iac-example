import os
import subprocess
import time
from typing import Any

import gradio as gr
import requests


FUNCTION_APP_URL = os.environ.get(
    "FUNCTION_APP_URL",
    ""
).rstrip("/")
FUNCTION_KEY = os.environ.get("FUNCTION_KEY", "")
AZURE_RESOURCE_GROUP = os.environ.get("AZURE_RESOURCE_GROUP", "")
PIPELINE_JOB_NAME = os.environ.get("PIPELINE_JOB_NAME", "")


APP_CSS = """
:root {
  --surface: #ffffff;
  --surface-soft: #f8fafc;
  --line: #e2e8f0;
  --text-main: #172033;
  --text-muted: #64748b;
  --accent: #2563eb;
  --accent-dark: #1d4ed8;
  --danger: #b91c1c;
}

.gradio-container {
  background: #f3f6fb;
  color: var(--text-main);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

#app-shell {
  max-width: 1180px;
  margin: 0 auto;
}

.app-hero {
  border: 1px solid var(--line);
  background: var(--surface);
  border-radius: 12px;
  padding: 22px 24px;
  margin-bottom: 14px;
}

.app-hero h1 {
  margin: 0 0 6px 0;
  font-size: 28px;
  line-height: 1.2;
  letter-spacing: 0;
}

.app-hero p {
  margin: 0;
  color: var(--text-muted);
  font-size: 14px;
}

.metric-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
}

.metric {
  border: 1px solid var(--line);
  background: var(--surface-soft);
  border-radius: 8px;
  padding: 12px;
}

.metric strong {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.metric span {
  display: block;
  font-size: 14px;
  color: var(--text-main);
  font-weight: 600;
}

.panel {
  border: 1px solid var(--line) !important;
  background: var(--surface) !important;
  border-radius: 12px !important;
  padding: 16px !important;
}

.panel-title {
  margin: 0 0 10px 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-main);
}

.panel-help {
  margin: -4px 0 12px 0;
  font-size: 12px;
  color: var(--text-muted);
}

.primary-action button {
  background: var(--accent) !important;
  color: white !important;
  border-color: var(--accent) !important;
}

.primary-action button:hover {
  background: var(--accent-dark) !important;
  border-color: var(--accent-dark) !important;
}

.danger-action button {
  color: var(--danger) !important;
  border-color: #fecaca !important;
}

textarea, input {
  border-radius: 8px !important;
}

.contain {
  border-radius: 12px !important;
}

footer {
  display: none !important;
}

@media (max-width: 900px) {
  .metric-row {
    grid-template-columns: 1fr;
  }
}
"""


ARCHITECTURE_HTML = """
<style>
.pipeline-wrap {font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;}
.pipeline-grid {display: grid; grid-template-columns: repeat(5, minmax(120px, 1fr)); gap: 10px; align-items: stretch;}
.pipeline-node {border: 1px solid #d9dee7; border-radius: 8px; padding: 12px; background: #fff; min-height: 86px;}
.pipeline-node strong {display: block; font-size: 14px; color: #1f2937; margin-bottom: 6px;}
.pipeline-node span {display: block; font-size: 12px; color: #4b5563; line-height: 1.35;}
.pipeline-arrow {display: flex; align-items: center; justify-content: center; color: #64748b; font-weight: 700;}
.pipeline-table {width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px;}
.pipeline-table th, .pipeline-table td {border-bottom: 1px solid #e5e7eb; padding: 8px 6px; text-align: left; vertical-align: top;}
.pipeline-table th {color: #374151; background: #f8fafc;}
@media (max-width: 900px) {
  .pipeline-grid {grid-template-columns: 1fr;}
  .pipeline-arrow {display: none;}
}
</style>
<div class="pipeline-wrap">
  <div class="pipeline-grid">
    <div class="pipeline-node"><strong>Gradio UI</strong><span>사용자가 파이프라인을 켜고 지하철 정보를 반영하는 화면입니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Ingest Function</strong><span>서울 지하철 API를 호출해 이벤트를 발행합니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Event Hub</strong><span>수집 이벤트를 파이프라인으로 전달하는 스트리밍 입구입니다.</span></div>
    <div class="pipeline-node"><strong>Pipeline Processing</strong><span>이벤트에서 필요한 필드만 정리해 저장소로 보냅니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Cosmos DB Events</strong><span>정제된 지하철 이벤트를 저장합니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Auto Index Function</strong><span>새 이벤트를 감지해 챗봇 검색용 임베딩을 만듭니다.</span></div>
    <div class="pipeline-node"><strong>Cosmos DB Vectors</strong><span>RAG 검색에 사용할 벡터 문서를 저장합니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Chat Function</strong><span>질문과 가까운 문서를 찾아 답변 생성을 요청합니다.</span></div>
    <div class="pipeline-arrow">→</div>
    <div class="pipeline-node"><strong>Azure OpenAI</strong><span>검색된 지하철 정보를 바탕으로 자연어 답변을 생성합니다.</span></div>
  </div>
  <table class="pipeline-table">
    <thead><tr><th>구성 요소</th><th>역할</th></tr></thead>
    <tbody>
      <tr><td>Pipeline ON/OFF</td><td>실시간 수집 이벤트가 챗봇 인덱스로 흘러가도록 파이프라인을 켜거나 끕니다.</td></tr>
      <tr><td>최신 정보 반영</td><td>선택한 역의 도착 정보를 가져와 파이프라인에 투입합니다.</td></tr>
      <tr><td>자동 인덱싱</td><td>저장소에 새 이벤트가 들어오면 Function이 자동으로 벡터 문서를 갱신합니다.</td></tr>
      <tr><td>챗봇</td><td>최근 반영된 벡터 문서를 검색해 답변과 참고 문서를 보여줍니다.</td></tr>
    </tbody>
  </table>
</div>
"""

HERO_HTML = """
<div class="app-hero">
  <h1>Subway RAG Lab</h1>
  <p>지하철 도착 정보를 파이프라인에 반영하고, Cosmos DB 벡터 검색과 Azure OpenAI로 답변을 확인합니다.</p>
  <div class="metric-row">
    <div class="metric"><strong>실습 흐름</strong><span>Pipeline ON → 정보 반영 → 질문</span></div>
    <div class="metric"><strong>데이터 경로</strong><span>Function → Event Hub → Cosmos</span></div>
    <div class="metric"><strong>검색 방식</strong><span>Auto Index → Vector Search</span></div>
  </div>
</div>
"""


def api_url(path: str) -> str:
    if not FUNCTION_APP_URL:
        raise RuntimeError("FUNCTION_APP_URL is required. Set it in gradio_app/.env.")
    url = f"{FUNCTION_APP_URL}/api/{path.lstrip('/')}"
    if FUNCTION_KEY:
        return f"{url}?code={FUNCTION_KEY}"
    return url


def post_json(path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    response = requests.post(api_url(path), json=payload or {}, timeout=60)
    response.raise_for_status()
    return response.json()


def get_json(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    response = requests.get(api_url(path), params=params or {}, timeout=60)
    response.raise_for_status()
    return response.json()


def az(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["az", *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=120
    )


def pipeline_state() -> str:
    missing = missing_pipeline_settings()
    if missing:
        return f"Pipeline 설정 필요: {', '.join(missing)}"
    result = az(
        "stream-analytics", "job", "show",
        "--resource-group", AZURE_RESOURCE_GROUP,
        "--name", PIPELINE_JOB_NAME,
        "--query", "jobState",
        "-o", "tsv"
    )
    if result.returncode != 0:
        return f"상태 확인 실패: {compact_error(result)}"
    state = result.stdout.strip() or "Unknown"
    if state == "Running":
        return "Pipeline ON"
    if state in {"Created", "Stopped"}:
        return "Pipeline OFF"
    return f"Pipeline {state}"


def start_pipeline() -> str:
    missing = missing_pipeline_settings()
    if missing:
        return f"Pipeline ON 불가 - 설정 필요: {', '.join(missing)}"
    current = pipeline_state()
    if current == "Pipeline ON":
        return "Pipeline ON - 이미 최신 정보 반영을 받을 준비가 되어 있습니다."
    result = az(
        "stream-analytics", "job", "start",
        "--resource-group", AZURE_RESOURCE_GROUP,
        "--name", PIPELINE_JOB_NAME,
        "--output-start-mode", "JobStartTime"
    )
    if result.returncode != 0:
        return f"Pipeline ON 실패: {compact_error(result)}"
    return "Pipeline ON - 이제 수집한 지하철 정보가 자동으로 챗봇 인덱스에 반영됩니다."


def stop_pipeline() -> str:
    missing = missing_pipeline_settings()
    if missing:
        return f"Pipeline OFF 불가 - 설정 필요: {', '.join(missing)}"
    result = az(
        "stream-analytics", "job", "stop",
        "--resource-group", AZURE_RESOURCE_GROUP,
        "--name", PIPELINE_JOB_NAME
    )
    if result.returncode != 0:
        message = compact_error(result)
        if "not running" not in message.lower():
            return f"Pipeline OFF 실패: {message}"
    return "Pipeline OFF - 기존에 반영된 데이터로 질문은 계속할 수 있습니다."


def reflect_station(station: str) -> str:
    station = station.strip() or "강남"
    try:
        payload = get_json("ingest", {"station": station})
    except requests.HTTPError as exc:
        return format_error(exc)
    except requests.RequestException as exc:
        return f"요청 실패: {exc}"

    published = payload.get("published", 0)
    collected_at = payload.get("collectedAtKst") or "-"
    events = payload.get("events", [])
    lines = [
        f"{station} 최신 정보 반영 요청 완료",
        f"기준 시각: {collected_at}",
        f"파이프라인 투입: {published}건",
        "",
        "자동 인덱싱은 보통 잠시 후 반영됩니다."
    ]
    if events:
        lines.append("")
        lines.append("수집 미리보기")
    for event in events:
        lines.append(
            f"- {event.get('lineName')} {event.get('direction')}: "
            f"{event.get('arrivalMessage')}"
        )
    return "\n".join(lines)


def refresh_and_reflect(station: str) -> tuple[str, str]:
    state = pipeline_state()
    if state != "Pipeline ON":
        state = start_pipeline()
        time.sleep(6)
    status = reflect_station(station)
    return state, status


def reindex() -> str:
    try:
        payload = post_json("reindex")
    except requests.HTTPError as exc:
        return format_error(exc)
    except requests.RequestException as exc:
        return f"요청 실패: {exc}"
    return f"관리용 재색인 완료: {payload.get('indexed', 0)}건, source={payload.get('source', '-')}"


def chat(message: str, history: list[dict[str, str]]) -> str:
    if not message.strip():
        return ""

    try:
        payload = post_json("chat", {"question": message, "topK": 5})
    except requests.HTTPError as exc:
        return format_error(exc)
    except requests.RequestException as exc:
        return f"요청 실패: {exc}"

    answer = payload.get("answer", "")
    citations = payload.get("citations", [])
    if not citations:
        return answer

    citation_lines = []
    for item in citations:
        title = item.get("title") or "untitled"
        station = item.get("stationName") or "-"
        line = item.get("lineName") or "-"
        collected_at = item.get("collectedAtKst") or "-"
        citation_lines.append(f"- {title} | {station} | {line} | {collected_at}")

    return f"{answer}\n\n참고 문서\n" + "\n".join(citation_lines)


def format_error(exc: requests.HTTPError) -> str:
    response = exc.response
    if response is None:
        return str(exc)
    try:
        payload = response.json()
    except ValueError:
        payload = response.text
    return f"HTTP {response.status_code}: {payload}"


def compact_error(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "unknown error").strip().splitlines()[-1]


def missing_pipeline_settings() -> list[str]:
    missing = []
    if not AZURE_RESOURCE_GROUP:
        missing.append("AZURE_RESOURCE_GROUP")
    if not PIPELINE_JOB_NAME:
        missing.append("PIPELINE_JOB_NAME")
    return missing


with gr.Blocks(title="Subway RAG Lab", elem_id="app-shell") as demo:
    gr.HTML(HERO_HTML)

    with gr.Accordion("전체 아키텍처", open=False):
        gr.HTML(ARCHITECTURE_HTML)

    with gr.Row(equal_height=True):
        with gr.Column(scale=2, elem_classes=["panel"]):
            gr.HTML('<p class="panel-title">Pipeline</p><p class="panel-help">실시간 반영 경로를 켜고 끕니다.</p>')
            pipeline_status = gr.Textbox(label="상태", value="확인 전", interactive=False)
            with gr.Row():
                refresh_button = gr.Button("상태 확인")
                start_button = gr.Button("Pipeline ON", elem_classes=["primary-action"])
                stop_button = gr.Button("Pipeline OFF", elem_classes=["danger-action"])

        with gr.Column(scale=3, elem_classes=["panel"]):
            gr.HTML('<p class="panel-title">최신 정보 반영</p><p class="panel-help">역명을 입력하면 수집 이벤트가 파이프라인을 통해 자동 인덱싱됩니다.</p>')
            with gr.Row():
                station = gr.Textbox(label="역명", value="강남", scale=3)
                reflect_button = gr.Button("정보 반영", scale=1, elem_classes=["primary-action"])
            status = gr.Textbox(label="작업 결과", lines=8)

    with gr.Accordion("관리용 수동 작업", open=False):
        gr.Markdown("자동 인덱싱이 지연되었거나 샘플 데이터를 다시 넣고 싶을 때만 사용합니다.")
        reindex_button = gr.Button("수동 재색인")
        reindex_button.click(reindex, outputs=status)

    with gr.Column(elem_classes=["panel"]):
        gr.HTML('<p class="panel-title">챗봇</p><p class="panel-help">반영된 지하철 정보를 기준으로 질문합니다. 답변 하단에는 참고 문서가 표시됩니다.</p>')
        gr.ChatInterface(
            fn=chat,
            chatbot=gr.Chatbot(height=440),
            textbox=gr.Textbox(
                placeholder="예: 강남역 2호선 최근 도착 정보를 요약해줘",
                label="질문"
            )
        )

    demo.load(pipeline_state, outputs=pipeline_status)
    refresh_button.click(pipeline_state, outputs=pipeline_status)
    start_button.click(start_pipeline, outputs=pipeline_status)
    stop_button.click(stop_pipeline, outputs=pipeline_status)
    reflect_button.click(refresh_and_reflect, inputs=station, outputs=[pipeline_status, status])


if __name__ == "__main__":
    demo.launch(css=APP_CSS)
