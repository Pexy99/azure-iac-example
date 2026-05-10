# Azure IaC Subway RAG Study

ARM 템플릿으로 Azure 리소스를 배포하고, Python Azure Functions로 지하철 데이터 수집부터 RAG 챗봇까지 확인하는 학습용 예제입니다.

## Architecture

```mermaid
flowchart TB
    UI["Gradio UI<br/>수집 / 질문 / Pipeline ON/OFF"]

    subgraph Collect["1. 최신 정보 수집"]
        Ingest["Function /api/ingest<br/>지하철 도착 정보 수집"]
        Subway["Seoul Open Data<br/>실시간 지하철 API"]
    end

    subgraph Pipe["2. Pipeline 처리"]
        EH["Event Hub<br/>이벤트 버퍼"]
        ASA["Stream Analytics<br/>필드 정제"]
        Events["Cosmos DB<br/>subway-events"]
    end

    subgraph Index["3. 자동 인덱싱"]
        Indexer["Function<br/>Cosmos Change Feed"]
        Embed["Azure OpenAI<br/>Embedding"]
        Vectors["Cosmos DB<br/>subway-vectors"]
    end

    subgraph Answer["4. RAG 챗봇"]
        Chat["Function /api/chat<br/>검색 + 프롬프트"]
        AOAI["Azure OpenAI<br/>Chat"]
    end

    Reindex["Function /api/reindex<br/>수동 재색인"]

    UI -->|"최신 정보 반영"| Ingest
    Ingest <--> Subway
    Ingest --> EH --> ASA --> Events
    Events --> Indexer --> Embed --> Vectors
    UI -->|"질문"| Chat
    Chat --> Vectors
    Chat --> AOAI
    AOAI --> Chat
    Chat --> UI
    Reindex -. "복구 / 샘플 색인" .-> Vectors
```

| Component | Role |
| --- | --- |
| Gradio UI | 학습자가 Pipeline ON/OFF, 자료 수집, 챗봇 질문을 한 화면에서 실행합니다. |
| Azure Function `/api/ingest` | 서울 열린데이터 지하철 API를 읽고 수집 이벤트를 Event Hub로 발행합니다. |
| Pipeline | Event Hub와 Stream Analytics를 묶은 처리 흐름이며, UI에서는 하나의 ON/OFF 대상으로 다룹니다. |
| Cosmos DB `subway-events` | Stream Analytics가 정제한 최신 지하철 이벤트를 저장합니다. |
| Cosmos DB Change Feed Function | 정제 이벤트가 들어오면 자동으로 임베딩을 만들고 벡터 저장소를 갱신합니다. |
| Cosmos DB `subway-vectors` | 챗봇 검색에 사용할 RAG 문서와 벡터를 저장합니다. |
| Azure OpenAI | 질문/문서 임베딩과 최종 한국어 답변 생성을 담당합니다. |

## Prerequisites

- Azure CLI
- Azure Functions Core Tools
- Python 3.11
- Azure subscription with Azure OpenAI access
- Seoul Open Data subway API key

## Deploy

```bash
cp .env.example .env
cp infra/azuredeploy.parameters.example.json infra/azuredeploy.parameters.json
```

Fill in `.env` and `infra/azuredeploy.parameters.json`, then deploy:

```bash
scripts/deploy-infra.sh

cd function_app
func azure functionapp publish <function-app-name>
```

Start Stream Analytics:

```bash
az stream-analytics job start \
  --resource-group <resource-group-name> \
  --name <stream-analytics-job-name> \
  --output-start-mode JobStartTime
```

## Smoke Test

```bash
curl "https://<function-app>.azurewebsites.net/api/ingest?station=강남"

curl -X POST "https://<function-app>.azurewebsites.net/api/reindex"

curl -X POST "https://<function-app>.azurewebsites.net/api/chat" \
  -H "Content-Type: application/json" \
  -d '{"question":"강남역 2호선 최근 도착 정보를 요약해줘"}'
```

## Expected Output

이 예제에서 확인할 핵심은 `수집 -> Pipeline 처리 -> 자동 임베딩 -> 챗봇 답변`이 한 번에 이어지는지입니다.

### 1. 자료 수집

`/api/ingest`를 호출하거나 Gradio UI에서 `최신 정보 반영`을 누르면 서울 열린데이터 API에서 특정 역의 실시간 도착 정보를 가져와 Event Hub로 발행합니다.

예상 응답:

```json
{
  "station": "서대문",
  "published": 4,
  "collectedAtKst": "2026-05-10 14:23:41 KST",
  "events": [
    {
      "lineName": "5호선",
      "direction": "충정로방면",
      "arrivalMessage": "전역 도착",
      "trainStatus": "전역도착"
    },
    {
      "lineName": "5호선",
      "direction": "충정로방면",
      "arrivalMessage": "9분 후 (동대문역사문화공원)",
      "trainStatus": "운행중"
    }
  ]
}
```

Gradio UI에서는 다음처럼 보입니다.

```text
서대문 수집 완료: Event Hub 발행 4건
기준 시각: 2026-05-10 14:23:41 KST

- 5호선 방화행 - 충정로방면: 전역 도착 (전역도착)
- 5호선 방화행 - 충정로방면: 9분 후 (동대문역사문화공원) (운행중)
- 5호선 마천행 - 광화문방면: 전전역 출발 (운행중)
```

### 2. Pipeline 처리

Pipeline이 ON이면 Event Hub에 들어온 이벤트를 Stream Analytics가 읽고, 필요한 필드만 정제해서 Cosmos DB `subway-events` 컨테이너에 저장합니다.

확인 포인트:

- Event Hub에는 원본 수집 이벤트가 들어갑니다.
- Stream Analytics는 이벤트를 거의 실시간으로 Cosmos DB에 전달합니다.
- Cosmos DB 문서에는 `stationName`, `lineName`, `direction`, `arrivalMessage`, `trainStatus`, `collectedAtKst` 같은 필드가 남습니다.

### 3. 자동 임베딩

Cosmos DB `subway-events`에 새 문서가 저장되면 Change Feed 기반 Function이 자동으로 실행됩니다. 이 함수가 도착 정보를 RAG용 문장으로 만들고, 임베딩 후 `subway-vectors` 컨테이너에 저장합니다.

예상 벡터 문서에 들어가는 내용:

```text
역: 서대문
노선: 5호선
방향: 충정로방면
도착 정보: 9분 후 (동대문역사문화공원)
상태: 운행중
수집 기준 시각: 2026-05-10 14:23:41 KST
```

### 4. 챗봇 답변

`/api/chat`을 호출하거나 Gradio UI에서 질문하면 질문을 임베딩하고, Cosmos DB 벡터 검색으로 관련 도착 정보를 찾은 뒤 Azure OpenAI가 한국어 답변을 생성합니다.

질문 예시:

```text
서대문역 5호선 지금 도착 정보 알려줘
```

예상 답변:

```text
서대문역 5호선 기준으로 현재 확인된 정보는 방화행 열차가 충정로방면 전역에 도착했으며,
다른 방화행 열차는 약 9분 후 도착 예정입니다. 마천행 열차는 광화문방면 전전역을 출발한 상태입니다.

기준 시각: 2026-05-10 14:23:41 KST
```

함께 확인할 수 있는 근거:

```text
- 서대문 / 5호선 / 충정로방면 / 2026-05-10 14:23:41 KST
- 서대문 / 5호선 / 광화문방면 / 2026-05-10 14:23:41 KST
```

### 5. Gradio에서 보는 화면

Gradio UI에서는 코드나 Azure Portal을 많이 보지 않고도 다음을 확인할 수 있습니다.

| Action | What You See |
| --- | --- |
| `Pipeline ON` | Stream Analytics Job이 시작되고 수집 이벤트가 Cosmos DB까지 흐를 준비가 됩니다. |
| `최신 정보 반영` | 선택한 역의 실시간 도착 정보가 Event Hub로 발행됩니다. |
| 자동 색인 | Cosmos DB Change Feed Function이 새 이벤트를 벡터 문서로 변환합니다. |
| 질문 입력 | 최신 수집 데이터를 근거로 지하철 도착 정보를 요약합니다. |
| `Pipeline OFF` | 실습 후 Stream Analytics Job을 중지해 비용을 줄입니다. |

## Gradio UI

Function key를 조회합니다.

```bash
az functionapp keys list \
  --resource-group <resource-group-name> \
  --name <function-app-name> \
  --query functionKeys.default -o tsv
```

`gradio_app/.env`를 만듭니다.

```bash
cp gradio_app/.env.example gradio_app/.env
```

`FUNCTION_KEY` 값을 채운 뒤 실행합니다. UI에서는 개별 리소스가 아니라 `Pipeline ON/OFF`, `최신 정보 반영`, `질문` 흐름으로 실습합니다.

```bash
python3 -m venv gradio_app/.venv
gradio_app/.venv/bin/python -m pip install -r gradio_app/requirements.txt
scripts/run-gradio.sh
```

기본 접속 주소는 `http://127.0.0.1:8008`입니다. 포트를 바꾸려면 `gradio_app/.env`의 `GRADIO_SERVER_PORT` 값을 수정합니다.

예시 화면:

![Gradio UI example](docs/images/gradio-example.jpg)

## 참고 사항

- API 키와 연결 문자열은 코드에 직접 넣지 않고 Function App 설정으로 주입합니다.
- Cosmos DB는 학습용 저사용량 비용을 줄이기 위해 serverless 모드로 구성합니다.
- Azure OpenAI chat 배포는 기본값이 `gpt-5-nano`이고, 배포 capacity는 `1`, 임베딩 차원은 `512`로 낮춰 비용과 벡터 저장 크기를 줄입니다.
- `ALLOW_LOCAL_EMBEDDING_FALLBACK=true`는 Azure OpenAI 임베딩 배포 전파가 늦을 때도 실습이 진행되도록 하는 옵션입니다. 실제 Azure 임베딩만 사용하려면 이 값을 끄면 됩니다.
- Stream Analytics는 Job이 실행 중일 때 비용이 발생합니다. 실습이 끝나면 `Pipeline OFF`로 중지합니다.
- Cosmos DB vector policy는 학습 중에는 새로 만드는 편이 가장 단순합니다. 데이터 생성 후에는 벡터 차원을 바꾸지 않는 편이 좋습니다.
- Pipeline은 정제 이벤트를 Cosmos DB에 저장하고, Cosmos DB Change Feed Function이 이를 감지해 벡터 인덱스를 자동 갱신합니다.
