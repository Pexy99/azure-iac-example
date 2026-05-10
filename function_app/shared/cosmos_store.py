import json
import logging
import os
from pathlib import Path

from azure.cosmos import CosmosClient
from azure.eventhub import EventData, EventHubProducerClient


class CosmosStore:
    def __init__(self):
        self.database_name = os.environ.get("COSMOS_DATABASE", "subway-rag")
        self.curated_name = os.environ.get("COSMOS_CURATED_CONTAINER", "subway-events")
        self.vector_name = os.environ.get("COSMOS_VECTOR_CONTAINER", "subway-vectors")
        endpoint = os.environ.get("COSMOS_ENDPOINT")
        key = os.environ.get("COSMOS_KEY")
        self.cosmos = CosmosClient(endpoint, credential=key) if endpoint and key else None

    @classmethod
    def from_env(cls) -> "CosmosStore":
        return cls()

    def publish_events(self, events: list[dict]) -> int:
        connection = os.environ.get("EVENT_HUB_CONNECTION")
        event_hub_name = os.environ.get("EVENT_HUB_NAME", "subway-events")
        if not connection:
            return len(events)

        producer = EventHubProducerClient.from_connection_string(
            conn_str=connection,
            eventhub_name=event_hub_name
        )
        with producer:
            batch = producer.create_batch()
            for event in events:
                batch.add(EventData(json.dumps(event, ensure_ascii=False)))
            producer.send_batch(batch)
        return len(events)

    def read_curated_documents(self, limit: int = 50) -> list[dict]:
        if not self.cosmos:
            return []
        container = self._container(self.curated_name)
        safe_limit = max(1, min(int(limit), 100))
        query = f"SELECT TOP {safe_limit} * FROM c"
        try:
            return list(
                container.query_items(
                    query=query,
                    enable_cross_partition_query=True
                )
            )
        except Exception:
            logging.exception("Failed to read curated Cosmos documents; falling back to samples")
            return []

    def read_sample_documents(self) -> list[dict]:
        sample_path = Path(__file__).resolve().parents[1] / "sample_docs" / "subway_faq.json"
        return json.loads(sample_path.read_text(encoding="utf-8"))

    def upsert_vector_document(self, document: dict) -> None:
        self._container(self.vector_name).upsert_item(document)

    def vector_search(self, embedding: list[float], top_k: int = 5) -> list[dict]:
        if not self.cosmos:
            return []
        container = self._container(self.vector_name)
        query = (
            "SELECT TOP @topK c.id, c.title, c.stationName, c.lineName, c.content, c.collectedAtKst, "
            "VectorDistance(c.embedding, @embedding) AS score "
            "FROM c ORDER BY VectorDistance(c.embedding, @embedding)"
        )
        params = [
            {"name": "@topK", "value": top_k},
            {"name": "@embedding", "value": embedding}
        ]
        return list(
            container.query_items(
                query=query,
                parameters=params,
                enable_cross_partition_query=True
            )
        )

    def _container(self, name: str):
        if not self.cosmos:
            raise RuntimeError("Cosmos DB settings are required for this operation.")
        return self.cosmos.get_database_client(self.database_name).get_container_client(name)
