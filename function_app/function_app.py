import json
import logging
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import azure.functions as func

from shared.cosmos_store import CosmosStore
from shared.openai_rag import OpenAiRag
from shared.subway_api import fetch_subway_arrivals, normalize_arrivals

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
KST = ZoneInfo("Asia/Seoul")


@app.route(route="ingest", methods=["GET", "POST"])
def ingest(req: func.HttpRequest) -> func.HttpResponse:
    station = req.params.get("station") or "강남"
    if req.method == "POST":
        try:
            station = req.get_json().get("station", station)
        except ValueError:
            pass

    events = normalize_arrivals(fetch_subway_arrivals(station))
    store = CosmosStore.from_env()
    event_count = store.publish_events(events)

    return json_response(
        {
            "station": station,
            "published": event_count,
            "events": events[:3],
            "collectedAt": utc_now(),
            "collectedAtKst": kst_now_label(),
            "hint": "Pipeline이 켜져 있으면 수집 이벤트가 자동으로 챗봇 인덱스에 반영됩니다."
        }
    )


@app.function_name(name="auto_index_subway_events")
@app.cosmos_db_trigger(
    arg_name="documents",
    database_name="%COSMOS_DATABASE%",
    container_name="%COSMOS_CURATED_CONTAINER%",
    connection="COSMOS_CONNECTION",
    lease_container_name="subway-leases",
    create_lease_container_if_not_exists="true"
)
def auto_index_subway_events(documents: func.DocumentList) -> None:
    if not documents:
        return

    store = CosmosStore.from_env()
    rag = OpenAiRag.from_env()
    indexed = 0
    for document in documents:
        doc = document.to_dict()
        try:
            upsert_vector_doc(store, rag, doc, source="stream-analytics")
            indexed += 1
        except Exception:
            logging.exception("Failed to auto-index subway event: %s", doc.get("id"))
    logging.info("Auto-indexed %s subway event documents", indexed)


@app.route(route="reindex", methods=["POST"])
def reindex(req: func.HttpRequest) -> func.HttpResponse:
    try:
        limit = int(req.params.get("limit") or "50")
        store = CosmosStore.from_env()
        rag = OpenAiRag.from_env()

        source = "cosmos"
        source_docs = store.read_curated_documents(limit=limit)
        if not source_docs:
            source = "sample"
            source_docs = store.read_sample_documents()

        indexed = 0
        for doc in source_docs:
            upsert_vector_doc(store, rag, doc, source=doc.get("source", source))
            indexed += 1

        return json_response({"indexed": indexed, "source": source})
    except Exception as exc:
        logging.exception("Failed to reindex subway documents")
        return json_response({"error": str(exc), "type": type(exc).__name__}, status_code=500)


@app.route(route="chat", methods=["POST"])
def chat(req: func.HttpRequest) -> func.HttpResponse:
    try:
        try:
            body = req.get_json()
        except ValueError:
            return json_response({"error": "JSON body is required."}, status_code=400)

        question = body.get("question")
        if not question:
            return json_response({"error": "question is required."}, status_code=400)

        store = CosmosStore.from_env()
        rag = OpenAiRag.from_env()
        question_embedding = rag.embed(question)
        matches = store.vector_search(question_embedding, top_k=int(body.get("topK", 5)))

        if not matches:
            return json_response(
                {
                    "answer": "아직 검색 가능한 지하철 문서가 없습니다. Pipeline을 켠 뒤 최신 정보를 반영해 주세요.",
                    "citations": []
                }
            )

        answer = rag.answer(question, matches)
        citations = [
            {
                "title": item.get("title"),
                "stationName": item.get("stationName"),
                "lineName": item.get("lineName"),
                "collectedAtKst": item.get("collectedAtKst"),
                "score": item.get("score")
            }
            for item in matches
        ]
        return json_response({"answer": answer, "citations": citations})
    except Exception as exc:
        logging.exception("Failed to answer subway chat request")
        return json_response({"error": str(exc), "type": type(exc).__name__}, status_code=500)


def doc_to_text(doc: dict) -> str:
    if doc.get("content"):
        return doc["content"]
    collected_at = doc.get("collectedAtKst") or format_kst(doc.get("receivedAt"))
    parts = [
        f"역명: {doc.get('stationName', '알 수 없음')}",
        f"노선: {doc.get('lineName', '알 수 없음')}",
        f"방향: {doc.get('direction', '알 수 없음')}",
        f"도착 메시지: {doc.get('arrivalMessage', '정보 없음')}",
        f"열차 상태: {doc.get('trainStatus', '정보 없음')}",
        f"수집 기준 시각: {collected_at}"
    ]
    return "\n".join(parts)


def upsert_vector_doc(store: CosmosStore, rag: OpenAiRag, doc: dict, source: str) -> None:
    text = doc_to_text(doc)
    embedding = rag.embed(text)
    collected_at = doc.get("collectedAtKst") or format_kst(doc.get("receivedAt"))
    store.upsert_vector_document(
        {
            "id": doc.get("id") or stable_id(text),
            "city": "seoul",
            "stationName": doc.get("stationName", "unknown"),
            "lineName": doc.get("lineName", "unknown"),
            "title": doc.get("title") or f"{doc.get('stationName', '지하철')} {doc.get('lineName', '')} 도착 정보",
            "content": text,
            "source": source,
            "collectedAtKst": collected_at,
            "receivedAt": doc.get("receivedAt"),
            "embedding": embedding,
            "indexedAt": utc_now(),
            "indexedAtKst": kst_now_label()
        }
    )


def stable_id(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def kst_now_label() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")


def format_kst(value: str | None) -> str:
    if not value:
        return "정보 없음"
    try:
        normalized = value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    except ValueError:
        return value


def json_response(payload: dict, status_code: int = 200) -> func.HttpResponse:
    return func.HttpResponse(
        json.dumps(payload, ensure_ascii=False, default=str),
        status_code=status_code,
        mimetype="application/json"
    )
