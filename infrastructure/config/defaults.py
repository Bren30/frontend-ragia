from dataclasses import dataclass


@dataclass
class ProjectConfig:
    project: str
    environment: str


@dataclass
class FrontendConfig:
    domain_name: str | None = None
    hosted_zone_id: str | None = None
    certificate_arn: str | None = None


@dataclass
class CoreConfig:
    enable_api_gateway: bool = True
    enable_appsync: bool = False
    enable_feedback_bucket: bool = False  # prefer CloudWatch logs


@dataclass
class RagConfig:
    vector_store: str = "opensearch"  # or "qdrant"
    deploy_cross_encoder: bool = False
    model_family: str = "nova"
    ingest_bucket_required: bool = True
    bedrock_region: str = "us-east-1"
    generation_model_id: str = "amazon.nova-pro-v1:0"
    embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    # Cross-encoder endpoint deployment is controlled only by deploy_cross_encoder.
