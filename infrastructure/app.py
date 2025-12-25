#!/usr/bin/env python3
import os
import sys
from pathlib import Path

import aws_cdk as cdk

# Ensure sibling modules (artifacts, infrastructure) are importable
sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.defaults import CoreConfig, FrontendConfig, ProjectConfig, RagConfig
from backend_stack import BackendStack
from frontend_stack import FrontendStack


def get_context(app: cdk.App) -> ProjectConfig:
    project = app.node.try_get_context("project") or os.getenv("PROJECT", "ragia")
    environment = app.node.try_get_context("env") or os.getenv("ENV", "dev")
    return ProjectConfig(project=project, environment=environment)


def get_rag_config(app: cdk.App) -> RagConfig:
    """
    Build RagConfig from CDK context/env to allow enabling cross-encoder, model IDs, etc.
    """
    return RagConfig(
        vector_store=app.node.try_get_context("vector_store") or "opensearch",
        deploy_cross_encoder=bool(
            app.node.try_get_context("deploy_cross_encoder")
            or os.getenv("DEPLOY_CROSS_ENCODER", "false").lower() == "true"
        ),
        bedrock_region=app.node.try_get_context("bedrock_region")
        or os.getenv("BEDROCK_REGION", RagConfig.bedrock_region),
        generation_model_id=app.node.try_get_context("generation_model_id")
        or os.getenv("GENERATION_MODEL_ID", RagConfig.generation_model_id),
        embedding_model_id=app.node.try_get_context("embedding_model_id")
        or os.getenv("EMBEDDING_MODEL_ID", RagConfig.embedding_model_id),
    )


app = cdk.App()
project_cfg = get_context(app)

# Domain-specific configs could also be loaded from context; using defaults for skeleton.
frontend_cfg = FrontendConfig()
core_cfg = CoreConfig()
rag_cfg = get_rag_config(app)

# Combined backend stack (RAG + Core API)
backend_stack = BackendStack(
    app,
    "BackendStack",
    project_cfg,
    rag_config=rag_cfg,
    core_config=core_cfg,
)

# Frontend stack depends on Core for API/Cognito endpoints
frontend_stack = FrontendStack(
    app,
    "FrontendStack",
    project_cfg,
    frontend_cfg,
    core_outputs=backend_stack.outputs,
)
frontend_stack.add_dependency(backend_stack)

app.synth()
