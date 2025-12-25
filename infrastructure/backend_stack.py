from __future__ import annotations

from typing import Any, Dict
from pathlib import Path
import json

import aws_cdk as cdk
from aws_cdk import (
    Stack,
    Token,
    custom_resources as cr,
    aws_appsync as appsync,
    aws_cognito as cognito,
    aws_dynamodb as dynamodb,
    aws_lambda_event_sources as lambda_event_sources,
    aws_iam as iam,
    aws_opensearchserverless as oss,
    aws_s3 as s3,
    aws_s3_notifications as s3_notifications,
    aws_ssm as ssm,
    aws_sqs as sqs,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
    aws_sagemaker as sagemaker,
)
from constructs import Construct

from artifacts.name_helper import make_name
from artifacts.resource_creator import ResourceCreator
from config.defaults import CoreConfig, ProjectConfig, RagConfig


class BackendStack(Stack):
    """
    Combined backend stack:
    - RAG data plane (tables, ingestion, OpenSearch)
    - Core API (AppSync + Lambdas)
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        project: ProjectConfig,
        rag_config: RagConfig,
        core_config: CoreConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.outputs: Dict[str, Any] = {}
        rc = ResourceCreator(self, project.project, project.environment)
        repo_root = Path(__file__).resolve().parents[1]

        # -----------------------
        # Base data stores
        # -----------------------
        workspaces_table = rc.create_dynamo_table(
            name="rag-workspaces",
            partition_key="workspace_id",
            sort_key="object_type",
        )
        workspaces_table.apply_removal_policy(cdk.RemovalPolicy.DESTROY)
        workspaces_table.add_global_secondary_index(
            index_name="by_object_type_idx",
            partition_key=dynamodb.Attribute(name="object_type", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="created_at", type=dynamodb.AttributeType.STRING),
        )

        documents_table = rc.create_dynamo_table(
            name="rag-documents",
            partition_key="workspace_id",
            sort_key="document_id",
        )
        documents_table.apply_removal_policy(cdk.RemovalPolicy.DESTROY)
        documents_table.add_global_secondary_index(
            index_name="by_compound_key_idx",
            partition_key=dynamodb.Attribute(name="workspace_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="compound_sort_key", type=dynamodb.AttributeType.STRING),
        )
        documents_table.add_global_secondary_index(
            index_name="by_status_idx",
            partition_key=dynamodb.Attribute(name="status", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="document_type", type=dynamodb.AttributeType.STRING),
        )

        sessions_table = rc.create_dynamo_table(
            name="rag-sessions",
            partition_key="session_id",
            sort_key="item_id",
        )
        sessions_table.apply_removal_policy(cdk.RemovalPolicy.DESTROY)

        # -----------------------
        # Storage and queues
        # -----------------------
        ingest_bucket: s3.IBucket | None = None
        if rag_config.ingest_bucket_required:
            ingest_bucket = rc.create_s3_bucket(
                bucket_type="rag-ingest",
                removal_policy=cdk.RemovalPolicy.DESTROY,
                encryption=s3.BucketEncryption.S3_MANAGED,
            )
        artifacts_bucket = rc.create_s3_bucket(
            bucket_type="rag-artifacts",
            removal_policy=cdk.RemovalPolicy.DESTROY,
            encryption=s3.BucketEncryption.S3_MANAGED,
        )

        dlq = rc.create_sqs_queue("rag-ingest-dlq")
        ingest_queue = rc.create_sqs_queue(
            "rag-ingest", dead_letter_queue=dlq, visibility_timeout=6 * 60
        )

        # -----------------------
        # IAM roles
        # -----------------------
        processing_role = rc.create_iam_role(service="lambda.amazonaws.com", name="rag-processing-role")
        ingest_role = rc.create_iam_role(service="lambda.amazonaws.com", name="rag-ingest-role")
        ws_role = rc.create_iam_role(service="lambda.amazonaws.com", name="core-workspaces-role")
        chat_role = rc.create_iam_role(service="lambda.amazonaws.com", name="rag-chat-role")
        sessions_role = rc.create_iam_role(service="lambda.amazonaws.com", name="core-sessions-role")
        messages_role = rc.create_iam_role(service="lambda.amazonaws.com", name="core-messages-role")

        # -----------------------
        # Lambda layers (shared)
        # -----------------------
        pypdf_layer = rc.create_lambda_layer(
            name="pypdf2",
            code_path=str(repo_root / "artifacts" / "layers" / "pypdf2"),
            description="PyPDF2 for PDF text extraction",
        )
        opensearchpy_layer = rc.create_lambda_layer(
            name="opensearch-py",
            code_path=str(repo_root / "artifacts" / "layers" / "opensearchpy"),
            description="opensearch-py for OpenSearch interactions",
        )
        requests_aws4auth_layer = rc.create_lambda_layer(
            name="requests-aws4auth",
            code_path=str(repo_root / "artifacts" / "layers" / "requests_aws4auth"),
            description="requests-aws4auth for OpenSearch authentication",
        )

        # -----------------------
        # Processing pipeline
        # -----------------------
        processing_fn = rc.create_lambda_function(
            name="rag-processing",
            code_path=str(repo_root / "artifacts" / "inline" / "processing"),
            handler="index.lambda_handler",
            role=processing_role,
            environment={
                "DOCUMENTS_TABLE_NAME": documents_table.table_name,
                "WORKSPACES_TABLE_NAME": workspaces_table.table_name,
                "BEDROCK_REGION": rag_config.bedrock_region,
                "GENERATION_MODEL_ID": rag_config.generation_model_id,
                "EMBEDDING_MODEL_ID": rag_config.embedding_model_id,
                "INGEST_BUCKET_NAME": ingest_bucket.bucket_name if ingest_bucket else "",
            },
            functionality="process",
            timeout_minutes=15,
            layers=[pypdf_layer, opensearchpy_layer, requests_aws4auth_layer],
        )
        documents_table.grant_read_write_data(processing_fn)
        workspaces_table.grant_read_write_data(processing_fn)
        if ingest_bucket:
            ingest_bucket.grant_read(processing_fn)
        # Bedrock invoke permissions (shared resource; no infra to create)
        processing_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=["*"],
            )
        )

        # Fan-out Map state for per-document processing.
        process_task = tasks.LambdaInvoke(
            self,
            "ProcessDocument",
            lambda_function=processing_fn,
            retry_on_service_exceptions=False,
            payload_response_only=True,
        )

        map_state = sfn.Map(
            self,
            "ProcessDocumentsMap",
            max_concurrency=20,
            items_path="$.documents",
        ).iterator(process_task)

        state_machine_definition = map_state
        state_machine = rc.create_step_function("rag-process-documents", state_machine_definition)

        # -----------------------
        # OpenSearch Serverless
        # -----------------------
        os_collection = None
        os_endpoint = ""
        os_collection_name = ""
        cross_encoder_endpoint = ""
        if rag_config.vector_store.lower() == "opensearch":
            os_collection_name = make_name(project.project, project.environment, "os", ["collection"])
            # OpenSearch Serverless collection used as the global vector store for RAG.
            encryption_policy = oss.CfnSecurityPolicy(
                self,
                "EncryptionPolicy",
                name=make_name(project.project, project.environment, "os", ["encrypt"])[:32],
                type="encryption",
                policy=json.dumps(
                    {
                        "Rules": [
                            {
                                "ResourceType": "collection",
                                "Resource": [f"collection/{os_collection_name[:32]}"],
                            }
                        ],
                        "AWSOwnedKey": True,
                    }
                ),
            )

            network_policy = oss.CfnSecurityPolicy(
                self,
                "NetworkPolicy",
                name=make_name(project.project, project.environment, "os", ["network"])[:32],
                type="network",
                policy=json.dumps(
                    [
                        {
                            "Rules": [
                                {
                                    "ResourceType": "collection",
                                    "Resource": [f"collection/{os_collection_name[:32]}"],
                                }
                            ],
                            "AllowFromPublic": True,
                        }
                    ]
                ),
            )
            network_policy.add_dependency(encryption_policy)

            os_collection = oss.CfnCollection(
                self,
                "OpenSearchCollection",
                name=os_collection_name[:32],
                type="VECTORSEARCH",
            )
            os_collection.add_dependency(network_policy)

            os_endpoint = os_collection.attr_collection_endpoint

            # Processing Lambda needs OpenSearch Serverless API access.
            processing_fn.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["aoss:APIAccessAll"],
                    resources=["*"],
                )
            )

            # Bootstrap Lambda + Custom Resource: creates the global "documents" index at deploy time
            bootstrap_role = rc.create_iam_role(
                service="lambda.amazonaws.com",
                name="rag-os-index-bootstrap-role",
            )
            bootstrap_role.add_to_policy(
                iam.PolicyStatement(
                    actions=["aoss:APIAccessAll"],
                    resources=["*"],
                )
            )
            index_bootstrap_fn = rc.create_lambda_function(
                name="os-index-bootstrap",
                code_path=str(repo_root / "artifacts" / "inline" / "core" / "index_bootstrap"),
                handler="index.lambda_handler",
                role=bootstrap_role,
                environment={
                    "OPENSEARCH_COLLECTION": os_collection_name[:32],
                    "OPENSEARCH_ENDPOINT": os_endpoint,
                    "OPENSEARCH_REGION": cdk.Aws.REGION,
                    "OPENSEARCH_INDEX_NAME": "documents",
                },
                functionality="infra",
                timeout_minutes=5,
                layers=[opensearchpy_layer, requests_aws4auth_layer],
            )

            # Data access policy for ingestion/infra.
            data_policy = oss.CfnAccessPolicy(
                self,
                "DataPolicy",
                name=f"{project.project}-{project.environment}-os-data"[:32],
                type="data",
                policy=json.dumps(
                    [
                        {
                            "Rules": [
                                {
                                    "ResourceType": "collection",
                                    "Resource": [f"collection/{os_collection_name[:32]}"],
                                    "Permission": [
                                        "aoss:CreateCollectionItems",
                                        "aoss:DeleteCollectionItems",
                                        "aoss:UpdateCollectionItems",
                                        "aoss:DescribeCollectionItems",
                                    ],
                                },
                                {
                                    "ResourceType": "index",
                                    "Resource": [f"index/{os_collection_name[:32]}/*"],
                                    "Permission": [
                                        "aoss:CreateIndex",
                                        "aoss:DeleteIndex",
                                        "aoss:UpdateIndex",
                                        "aoss:DescribeIndex",
                                        "aoss:ReadDocument",
                                        "aoss:WriteDocument",
                                    ],
                                },
                            ],
                            "Principal": [
                                processing_fn.role.role_arn,
                                index_bootstrap_fn.role.role_arn,
                            ],
                        }
                    ]
                ),
            )

            data_policy.add_dependency(os_collection)

            # Custom resource ensures the "documents" index exists before ingestion runs.
            index_provider = cr.Provider(
                self,
                "DocumentsIndexBootstrapProvider",
                on_event_handler=index_bootstrap_fn,
            )
            documents_index_cr = cdk.CustomResource(
                self,
                "DocumentsIndexBootstrap",
                service_token=index_provider.service_token,
                properties={
                    "CollectionName": os_collection_name[:32],
                    "IndexName": "documents",
                },
            )
            documents_index_cr.node.add_dependency(os_collection)
            documents_index_cr.node.add_dependency(data_policy)

            # Ensure index exists before any processing pipeline can run.
            processing_fn.node.add_dependency(documents_index_cr)
            state_machine.node.add_dependency(documents_index_cr)

            # Expose to Lambdas if needed later
            processing_fn.add_environment("OPENSEARCH_COLLECTION", os_collection_name[:32])
            processing_fn.add_environment("OPENSEARCH_ENDPOINT", os_endpoint)
            processing_fn.add_environment("VECTOR_STORE_KIND", "opensearch")
            processing_fn.add_environment("OPENSEARCH_REGION", cdk.Aws.REGION)

            # SSM helper for out-of-band consumers (optional).
            ssm.StringParameter(
                self,
                "OsCollectionEndpointParam",
                parameter_name=f"/{project.project}/{project.environment}/rag/os/endpoint",
                string_value=os_endpoint,
            )

        # -----------------------
        # Optional CrossEncoder
        # -----------------------
        if rag_config.deploy_cross_encoder:
            hf_image = "344092236506.dkr.ecr.us-east-1.amazonaws.com/ragia/hf-pytorch-inference:2.6.0"
            # Only enforce the region when it's concrete at synth time; otherwise it's a token
            # resolved at deploy (and the deploy will fail if the image isn't in that region).
            if not Token.is_unresolved(cdk.Aws.REGION) and cdk.Aws.REGION != "us-east-1":
                raise ValueError(
                    "Cross-encoder image is hosted in us-east-1 ECR; deploy this stack in us-east-1 or publish the image to the target region."
                )
            model_role = rc.create_iam_role(
                service="sagemaker.amazonaws.com",
                name="crossencoder-model-role",
                managed_policies=[iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSageMakerFullAccess")],
            )
            model = rc.create_sagemaker_model(
                name="crossencoder-v2",
                image_uri=hf_image,
                model_data_url=None,
                execution_role_arn=model_role.role_arn,
                environment={
                    "HF_TASK": "text-classification",
                    "HF_MODEL_ID": "cross-encoder/ms-marco-MiniLM-L-6-v2"
                },
            )

            endpoint_config, endpoint = rc.create_sagemaker_serverless_endpoint(
                name="crossencoder-v2",
                model_name=model.model_name,
                memory_mb=4096,
                max_concurrency=5,
            )

            if "model" in locals():
                endpoint_config.add_dependency(model)
                endpoint.add_dependency(model)
            endpoint.add_dependency(endpoint_config)

            cross_encoder_endpoint = endpoint.endpoint_name

            ssm.StringParameter(
                self,
                "CrossEncoderEndpointParam",
                parameter_name=f"/{project.project}/{project.environment}/rag/crossencoder/endpoint",
                string_value=cross_encoder_endpoint,
            )

        # -----------------------
        # Ingestion pipeline
        # -----------------------
        ingestion_fn = rc.create_lambda_function(
            name="rag-ingestion",
            code_path=str(repo_root / "artifacts" / "inline" / "ingestion"),
            handler="index.lambda_handler",
            role=ingest_role,
            environment={
                "STATE_MACHINE_ARN": state_machine.state_machine_arn,
                "VECTOR_STORE_KIND": rag_config.vector_store.lower(),
                "INGEST_BUCKET_NAME": ingest_bucket.bucket_name if ingest_bucket else "",
            },
            functionality="ingest",
            timeout_minutes=5,
        )

        state_machine.grant_start_execution(ingestion_fn)
        ingest_queue.grant_consume_messages(ingestion_fn)
        ingestion_fn.add_event_source(lambda_event_sources.SqsEventSource(ingest_queue))

        if ingest_bucket:
            ingest_bucket.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3_notifications.SqsDestination(ingest_queue),
            )

        # -----------------------
        # Auth (Cognito)
        # -----------------------
        # Cognito UserPool + client + groups
        user_pool = cognito.UserPool(
            self,
            "CoreUserPool",
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True, username=True),
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )
        user_pool_client = user_pool.add_client(
            "CoreUserPoolClient",
            auth_flows=cognito.AuthFlow(user_password=True, user_srp=True),
        )
        for group_name in ["admin", "user", "viewer"]:
            cognito.CfnUserPoolGroup(
                self,
                f"Group{group_name.capitalize()}",
                user_pool_id=user_pool.user_pool_id,
                group_name=group_name,
            )

        # -----------------------
        # Lambdas + IAM
        # -----------------------
        # Workspaces CRUD (AppSync datasource)
        ws_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "aoss:DescribeCollection",
                    "aoss:ListCollections",
                ],
                resources=["*"],
            )
        )
        ws_fn = rc.create_lambda_function(
            name="core-workspaces",
            code_path=str(repo_root / "artifacts" / "inline" / "core" / "workspaces"),
            handler="index.lambda_handler",
            role=ws_role,
            environment={
                "WORKSPACES_TABLE_NAME": workspaces_table.table_name,
                "DOCUMENTS_TABLE_NAME": documents_table.table_name,
                "INGEST_BUCKET_NAME": ingest_bucket.bucket_name if ingest_bucket else "",
                "STATE_MACHINE_ARN": state_machine.state_machine_arn,
                "OPENSEARCH_ENDPOINT": os_endpoint,
                "OPENSEARCH_REGION": cdk.Aws.REGION,
                "EMBEDDING_MODEL_ID": rag_config.embedding_model_id,
                "BEDROCK_REGION": rag_config.bedrock_region,
            },
            functionality="core-api",
            timeout_minutes=5,
        )
        workspaces_table.grant_read_write_data(ws_fn)
        documents_table.grant_read_write_data(ws_fn)
        ws_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=["*"],
            )
        )
        if ingest_bucket:
            ingest_bucket.grant_read_write(ws_fn)
        state_machine.grant_start_execution(ws_fn)

        # Chat Lambda + role (AppSync datasource).
        chat_fn = rc.create_lambda_function(
            name="rag-chat",
            code_path=str(repo_root / "artifacts" / "inline" / "core" / "chat"),
            handler="index.lambda_handler",
            role=chat_role,
            environment={
                "WORKSPACES_TABLE_NAME": workspaces_table.table_name,
                "DOCUMENTS_TABLE_NAME": documents_table.table_name,
                "SESSIONS_TABLE_NAME": sessions_table.table_name,
                "OPENSEARCH_ENDPOINT": os_endpoint,
                "OPENSEARCH_REGION": cdk.Aws.REGION,
                "EMBEDDING_MODEL_ID": rag_config.embedding_model_id,
                "GENERATION_MODEL_ID": rag_config.generation_model_id,
                "BEDROCK_REGION": rag_config.bedrock_region,
                "CROSS_ENCODER_ENDPOINT": cross_encoder_endpoint,
                "CROSS_ENCODER_INVOCATION_MODE": "serverless",
            },
            functionality="core-api",
            timeout_minutes=5,
            layers=[
                opensearchpy_layer,
                requests_aws4auth_layer,
            ],
        )
        workspaces_table.grant_read_data(chat_fn)
        documents_table.grant_read_data(chat_fn)
        sessions_table.grant_read_write_data(chat_fn)
        chat_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=["*"],
            )
        )
        chat_role.add_to_policy(
            iam.PolicyStatement(
                actions=["aoss:APIAccessAll"],
                resources=["*"],
            )
        )
        chat_role.add_to_policy(
            iam.PolicyStatement(
                actions=["sagemaker:InvokeEndpoint"],
                resources=["*"],
            )
        )

        # Chat only needs access to the final documents index.
        chat_data_policy = oss.CfnAccessPolicy(
            self,
            "ChatDataPolicy",
            name=f"{project.project}-{project.environment}-os-chat-data"[:32],
            type="data",
            policy=json.dumps(
                [
                    {
                        "Rules": [
                            {
                                "ResourceType": "index",
                                "Resource": [f"index/{os_collection_name[:32]}/documents"],
                                "Permission": [
                                    "aoss:ReadDocument",
                                    "aoss:WriteDocument",
                                ],
                            }
                        ],
                        "Principal": [chat_role.role_arn],
                    }
                ]
            ),
        )
        
        chat_data_policy.add_dependency(os_collection)

        # Sessions management (AppSync datasource)
        sessions_fn = rc.create_lambda_function(
            name="core-sessions",
            code_path=str(repo_root / "artifacts" / "inline" / "core" / "sessions"),
            handler="index.lambda_handler",
            role=sessions_role,
            environment={
                "SESSIONS_TABLE_NAME": sessions_table.table_name,
                "INGEST_BUCKET_NAME": ingest_bucket.bucket_name if ingest_bucket else "",
            },
            functionality="core-api",
            timeout_minutes=5,
        )
        sessions_table.grant_read_write_data(sessions_fn)
        if ingest_bucket:
            ingest_bucket.grant_read_write(sessions_fn)

        # Messages persistence (AppSync datasource)
        messages_fn = rc.create_lambda_function(
            name="core-messages",
            code_path=str(repo_root / "artifacts" / "inline" / "core" / "messages"),
            handler="index.lambda_handler",
            role=messages_role,
            environment={
                "SESSIONS_TABLE_NAME": sessions_table.table_name,
            },
            functionality="core-api",
            timeout_minutes=5,
        )
        sessions_table.grant_read_write_data(messages_fn)

        # -----------------------
        # AppSync API + resolvers
        # -----------------------
        # Default UserPool auth; IAM used for trusted internal mutations (streaming).
        api = appsync.GraphqlApi(
            self,
            "CoreGraphqlApi",
            name=f"{project.project}-{project.environment}-core-api",
            schema=appsync.SchemaFile.from_asset(
                str(repo_root / "infrastructure" / "schema" / "workspaces.graphql")
            ),
            authorization_config=appsync.AuthorizationConfig(
                default_authorization=appsync.AuthorizationMode(
                    authorization_type=appsync.AuthorizationType.USER_POOL,
                    user_pool_config=appsync.UserPoolConfig(user_pool=user_pool),
                ),
                additional_authorization_modes=[
                    appsync.AuthorizationMode(
                        authorization_type=appsync.AuthorizationType.IAM
                    )
                ]
            ),
            xray_enabled=True,
        )

        # Only the chat Lambda can publish streaming messages.
        chat_fn.add_environment("APP_SYNC_API_URL", api.graphql_url)
        chat_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["appsync:GraphQL"],
                resources=[
                    f"{api.arn}/types/Mutation/fields/publishMessage"
                ],
            )
        )

        ds_ws = api.add_lambda_data_source("WorkspacesLambdaDS", ws_fn)
        ds_sessions = api.add_lambda_data_source("SessionsLambdaDS", sessions_fn)
        ds_messages = api.add_lambda_data_source("MessagesLambdaDS", messages_fn)
        ds_chat = api.add_lambda_data_source("ChatLambdaDS", chat_fn)

        ds_ws.create_resolver(
            "ListWorkspacesResolver", type_name="Query", field_name="listWorkspaces"
        )
        ds_ws.create_resolver(
            "GetWorkspaceResolver", type_name="Query", field_name="getWorkspace"
        )
        ds_ws.create_resolver(
            "ListDocumentsResolver", type_name="Query", field_name="listDocuments"
        )
        ds_ws.create_resolver(
            "CreateWorkspaceResolver", type_name="Mutation", field_name="createWorkspace"
        )
        ds_ws.create_resolver(
            "PresignUploadResolver", type_name="Mutation", field_name="presignUpload"
        )
        ds_ws.create_resolver(
            "StartReindexResolver", type_name="Mutation", field_name="startReindex"
        )
        ds_ws.create_resolver(
            "DeleteWorkspaceResolver", type_name="Mutation", field_name="deleteWorkspace"
        )
        ds_ws.create_resolver(
            "DeleteDocumentResolver", type_name="Mutation", field_name="deleteDocument"
        )
        ds_sessions.create_resolver("ListSessionsResolver", type_name="Query", field_name="listSessions")
        ds_sessions.create_resolver("GetSessionResolver", type_name="Query", field_name="getSession")
        ds_sessions.create_resolver("GetUploadFileUrlResolver", type_name="Query", field_name="getUploadFileURL")
        ds_sessions.create_resolver("GetFileUrlResolver", type_name="Query", field_name="getFileURL")
        ds_sessions.create_resolver("CreateSessionResolver", type_name="Mutation", field_name="createSession")
        ds_sessions.create_resolver("DeleteSessionResolver", type_name="Mutation", field_name="deleteSession")
        ds_sessions.create_resolver("DeleteUserSessionsResolver", type_name="Mutation", field_name="deleteUserSessions")
        ds_chat.create_resolver("RunChatResolver", type_name="Mutation", field_name="runChat")
        ds_messages.create_resolver("PublishMessageResolver", type_name="Mutation", field_name="publishMessage")

        # -----------------------
        # Outputs
        # -----------------------
        self.outputs.update(
            {
                "documents_table": documents_table.table_name,
                "workspaces_table": workspaces_table.table_name,
                "sessions_table": sessions_table.table_name,
                "ingest_queue": ingest_queue.queue_name,
                "ingest_bucket": ingest_bucket.bucket_name if ingest_bucket else "",
                "artifacts_bucket": artifacts_bucket.bucket_name,
                "state_machine_arn": state_machine.state_machine_arn,
                "vector_store": rag_config.vector_store.lower(),
                "opensearch_endpoint": os_endpoint,
                "opensearch_collection": os_collection_name,
                "opensearch_region": cdk.Aws.REGION,
                "bedrock_region": rag_config.bedrock_region,
                "generation_model_id": rag_config.generation_model_id,
                "embedding_model_id": rag_config.embedding_model_id,
                "cross_encoder_endpoint": cross_encoder_endpoint,
                "cross_encoder_invocation_mode": "serverless",
                "core_api_endpoint": api.graphql_url,
                "user_pool_id": user_pool.user_pool_id,
                "user_pool_client_id": user_pool_client.user_pool_client_id,
            }
        )

        cdk.CfnOutput(self, "RagDocumentsTable", value=documents_table.table_name)
        cdk.CfnOutput(self, "RagWorkspacesTable", value=workspaces_table.table_name)
        cdk.CfnOutput(self, "RagSessionsTable", value=sessions_table.table_name)
        cdk.CfnOutput(self, "RagIngestQueue", value=ingest_queue.queue_name)
        if ingest_bucket:
            cdk.CfnOutput(self, "RagIngestBucket", value=ingest_bucket.bucket_name)
        cdk.CfnOutput(self, "RagStateMachine", value=state_machine.state_machine_arn)
        cdk.CfnOutput(self, "RagVectorStoreKind", value=rag_config.vector_store.lower())

        cdk.CfnOutput(self, "CoreGraphqlUrl", value=api.graphql_url)
        cdk.CfnOutput(self, "UserPoolId", value=user_pool.user_pool_id)
        cdk.CfnOutput(self, "UserPoolClientId", value=user_pool_client.user_pool_client_id)
