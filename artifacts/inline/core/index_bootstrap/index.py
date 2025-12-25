import os
import time
import json
import boto3
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

OPENSEARCH_ENDPOINT = os.environ["OPENSEARCH_ENDPOINT"]
OPENSEARCH_REGION = os.environ.get("OPENSEARCH_REGION", "us-east-1")
INDEX_NAME = os.environ.get("OPENSEARCH_INDEX_NAME", "documents")

def get_client() -> OpenSearch:
    session = boto3.Session()
    credentials = session.get_credentials()

    awsauth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        OPENSEARCH_REGION,
        "aoss",
        session_token=credentials.token,
    )

    host = OPENSEARCH_ENDPOINT.replace("https://", "").rstrip("/")

    return OpenSearch(
        hosts=[{"host": host, "port": 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=60,
        max_retries=3,
        retry_on_timeout=True,
    )

def ensure_index(client: OpenSearch, index_name: str) -> None:
    if client.indices.exists(index=index_name):
        print(f"Index '{index_name}' already exists")
        return

    print(f"Creating index '{index_name}'")

    body = {
        "settings": {
            "index": {
                "knn": True
            }
        },
        "mappings": {
            "properties": {
                "workspace_id": {
                    "type": "keyword"
                },
                "content": {
                    "type": "text"
                },
                "embedding": {
                    "type": "knn_vector",
                    "dimension": 1024,
                    "method": {
                        "name": "hnsw",
                        "engine": "faiss",
                        "space_type": "cosinesimil"
                    }
                },
                "document_id": {
                    "type": "keyword"
                },
                "chunk_id": {
                    "type": "keyword"
                },
                "source": {
                    "type": "keyword"
                },
                "metadata": {
                    "type": "object",
                    "enabled": True
                },
                "created_at": {
                    "type": "date"
                }
            }
        }
    }

    client.indices.create(index=index_name, body=body)
    print(f"Index '{index_name}' created")

def lambda_handler(event, context):
    print("Bootstrap index start")
    print("Event:", json.dumps(event))

    client = get_client()

    # Retry explícito por propagación de policies
    for attempt in range(10):
        try:
            ensure_index(client, INDEX_NAME)
            print("Bootstrap index completed")
            return {"status": "ok"}
        except Exception as e:
            print({
                "stage": "create_index_failed",
                "attempt": attempt + 1,
                "error": str(e),
            })
            time.sleep(15)

    raise RuntimeError(f"Failed to create index '{INDEX_NAME}' after retries")
