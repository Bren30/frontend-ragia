from dataclasses import dataclass


@dataclass
class RagModels:
    bedrock_region: str = "us-east-1"
    generation_model_id: str = "amazon.nova-pro-v1:0"
    embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    deploy_cross_encoder: bool = False


@dataclass
class RagVectorStore:
    kind: str = "opensearch"  # or qdrant


@dataclass
class RagFeatureFlags:
    ingest_bucket_required: bool = True
    hybrid_search: bool = False


@dataclass
class RagStackConfig:
    models: RagModels = RagModels()
    vector_store: RagVectorStore = RagVectorStore()
    features: RagFeatureFlags = RagFeatureFlags()
