from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional, Any, Dict

from aws_cdk import (
    Duration,
    Tags,
    aws_dynamodb as dynamodb,
    aws_events as events,
    aws_iam as iam,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_secretsmanager as secretsmanager,
    aws_sns as sns,
    aws_sqs as sqs,
    aws_stepfunctions as sf,
    aws_stepfunctions_tasks as tasks,
    aws_sagemaker as sagemaker,
)

from artifacts.name_helper import make_name


class SERVICES(str, Enum):
    IAM_POLICY = "iam-policy"
    IAM_ROLE = "iam-role"
    S3_BUCKET = "s3"
    LAMBDA_FUNCTION = "lambda"
    LAMBDA_LAYER = "lambda-layer"
    STEP_FUNCTION = "step-function"
    SQS_QUEUE = "sqs"
    SNS_TOPIC = "sns"
    DYNAMO_TABLE = "dynamodb"
    SECRETS_MANAGER_SECRET = "secret"
    EVENT_BRIDGE = "event-bridge"
    SAGEMAKER_MODEL = "sm-model"
    SAGEMAKER_ENDPOINT = "sm-endpoint"


@dataclass
class NameContext:
    project: str
    environment: str
    business_unit: str | None = None

    def name(self, resource: SERVICES, *parts: str) -> str:
        descriptive: list[str] = [p for p in parts if p]
        return make_name(self.project, self.environment, resource.value, descriptive)


class ResourceCreator:
    """
    Helper to create AWS resources with consistent naming and tagging.
    This is a lightweight subset tailored for the RAG stacks (no DMS/Glue).
    """

    def __init__(
        self,
        stack,
        project: str,
        environment: str,
        business_unit: Optional[str] = None,
        owner: str | None = None,
        project_id: str | None = None,
        tech_owner: str | None = None,
    ) -> None:
        self.stack = stack
        self.name_ctx = NameContext(project=project, environment=environment, business_unit=business_unit)
        self.owner = owner
        self.project_id = project_id
        self.tech_owner = tech_owner

    def _tag(self, resource, name: str, service_name: str) -> None:
        if self.owner:
            Tags.of(resource).add("Owner", self.owner)
            Tags.of(resource).add("Owner_Modifiedby", self.owner)
        Tags.of(resource).add("Name", name)
        Tags.of(resource).add("Application_Name", self.name_ctx.project)
        Tags.of(resource).add("Environment", self.name_ctx.environment.upper())
        Tags.of(resource).add("Service_Name", service_name)
        if self.project_id:
            Tags.of(resource).add("Project_Code", self.project_id)
        if self.tech_owner:
            Tags.of(resource).add("Tech_Owner", self.tech_owner)
        if self.name_ctx.business_unit:
            Tags.of(resource).add(
                "Business_Unit",
                self.name_ctx.business_unit.upper().replace("-", "_"),
            )

    def create_lambda_task(self, name: str, lambda_function: _lambda.Function) -> tasks.LambdaInvoke:
        return tasks.LambdaInvoke(
            self.stack,
            name,
            lambda_function=lambda_function,
            retry_on_service_exceptions=False,
            payload_response_only=True,
        )

    def create_iam_policy_statement(self, actions: Iterable[str] = (), resources: Iterable[str] = ()) -> iam.PolicyStatement:
        return iam.PolicyStatement(actions=list(actions), resources=list(resources))

    def create_iam_policy(self, name: str, actions: Iterable[str], resources: Iterable[str]) -> iam.Policy:
        policy_name = self.name_ctx.name(SERVICES.IAM_POLICY, name)
        policy = iam.Policy(self.stack, policy_name, policy_name=policy_name)
        policy.add_statements(iam.PolicyStatement(actions=list(actions), resources=list(resources)))
        self._tag(policy, policy_name, "AWS IAM")
        return policy

    def create_iam_role(
        self,
        service: str,
        name: str,
        *,
        managed_policies: Optional[list[iam.IManagedPolicy]] = None,
    ) -> iam.Role:
        role_name = self.name_ctx.name(SERVICES.IAM_ROLE, name)
        role = iam.Role(
            self.stack,
            role_name,
            role_name=role_name,
            assumed_by=iam.ServicePrincipal(service),
        )
        if managed_policies:
            for mp in managed_policies:
                role.add_managed_policy(mp)
        self._tag(role, role_name, "AWS IAM")
        return role

    def create_step_function(self, name: str, definition: sf.IChainable) -> sf.StateMachine:
        sf_name = self.name_ctx.name(SERVICES.STEP_FUNCTION, name)
        sm = sf.StateMachine(self.stack, sf_name, state_machine_name=sf_name, definition=definition)
        self._tag(sm, sf_name, "AWS Step Functions")
        return sm

    def create_sqs_queue(
        self,
        name: str,
        dead_letter_queue: Optional[sqs.IQueue] = None,
        visibility_timeout: Optional[int] = None,
    ) -> sqs.Queue:
        queue_name = self.name_ctx.name(SERVICES.SQS_QUEUE, name)
        dlq = None
        if dead_letter_queue:
            dlq = sqs.DeadLetterQueue(queue=dead_letter_queue, max_receive_count=3)
        queue = sqs.Queue(
            self.stack,
            queue_name,
            queue_name=queue_name,
            dead_letter_queue=dlq,
            visibility_timeout=Duration.seconds(visibility_timeout)
            if visibility_timeout
            else None,
        )
        self._tag(queue, queue_name, "AWS SQS")
        return queue

    def create_sns_topic(self, name: str) -> sns.Topic:
        topic_name = self.name_ctx.name(SERVICES.SNS_TOPIC, name)
        topic = sns.Topic(self.stack, topic_name, topic_name=topic_name)
        self._tag(topic, topic_name, "AWS SNS")
        return topic

    def create_s3_bucket(self, bucket_type: str, *, removal_policy=None, encryption=None) -> s3.Bucket:
        bucket_name = self.name_ctx.name(SERVICES.S3_BUCKET, bucket_type)
        bucket = s3.Bucket(
            self.stack,
            bucket_name,
            bucket_name=bucket_name,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=removal_policy,
            encryption=encryption,
        )
        self._tag(bucket, bucket_name, "AWS S3")
        return bucket

    def create_dynamo_table(
        self,
        name: str,
        partition_key: str,
        sort_key: Optional[str] = None,
        billing_mode: dynamodb.BillingMode = dynamodb.BillingMode.PAY_PER_REQUEST,
    ) -> dynamodb.Table:
        table_name = self.name_ctx.name(SERVICES.DYNAMO_TABLE, name)
        table = dynamodb.Table(
            self.stack,
            table_name,
            table_name=table_name,
            partition_key=dynamodb.Attribute(name=partition_key, type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name=sort_key, type=dynamodb.AttributeType.STRING) if sort_key else None,
            billing_mode=billing_mode,
        )
        self._tag(table, table_name, "AWS DynamoDB")
        return table

    def create_lambda_function(
        self,
        name: str,
        code_path: str,
        handler: str,
        role: iam.Role,
        *,
        functionality: str = "data-processing",
        environment: Optional[dict[str, str]] = None,
        layers: Optional[list[_lambda.ILayerVersion]] = None,
        timeout_minutes: int = 5,
    ) -> _lambda.Function:
        lambda_name = self.name_ctx.name(SERVICES.LAMBDA_FUNCTION, functionality, name)
        fn = _lambda.Function(
            self.stack,
            lambda_name,
            function_name=lambda_name,
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler=handler,
            code=_lambda.Code.from_asset(code_path),
            role=role,
            environment=environment or {},
            layers=layers or [],
            timeout=Duration.minutes(timeout_minutes),
        )
        fn.role.add_to_policy(
            iam.PolicyStatement(
                actions=["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
                resources=[f"arn:aws:logs:*:*:log-group:/aws/lambda/{lambda_name}:*"],
            )
        )
        self._tag(fn, lambda_name, "AWS Lambda")
        return fn

    def create_secret(self, name: str, secret_value: str) -> secretsmanager.Secret:
        secret_name = self.name_ctx.name(SERVICES.SECRETS_MANAGER_SECRET, name)
        secret = secretsmanager.Secret(self.stack, secret_name, secret_name=secret_name, secret_string_value=secret_value)
        self._tag(secret, secret_name, "AWS Secrets Manager")
        return secret

    def create_event_bridge_rule(self, name: str, *, minute: str = "0", hour: str = "*/2", week_day: str = "*") -> events.Rule:
        rule_name = self.name_ctx.name(SERVICES.EVENT_BRIDGE, name)
        rule = events.Rule(
            self.stack,
            rule_name,
            rule_name=rule_name,
            schedule=events.Schedule.cron(minute=minute, hour=hour, week_day=week_day, month="*", year="*"),
        )
        self._tag(rule, rule_name, "AWS Event Bridge")
        return rule

    def create_lambda_layer(self, name: str, code_path: str, description: str = "") -> _lambda.LayerVersion:
        layer_name = self.name_ctx.name(SERVICES.LAMBDA_LAYER, name)
        layer = _lambda.LayerVersion(
            self.stack,
            layer_name,
            code=_lambda.Code.from_asset(code_path),
            layer_version_name=layer_name,
            description=description or f"Layer {layer_name}",
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_11],
        )
        self._tag(layer, layer_name, "AWS Lambda")
        return layer

    def create_sagemaker_model(
        self,
        name: str,
        image_uri: str,
        model_data_url: str | None,
        execution_role_arn: str,
        *,
        environment: Optional[Dict[str, str]] = None,
    ) -> sagemaker.CfnModel:
        model_name = self.name_ctx.name(SERVICES.SAGEMAKER_MODEL, name)[:63]
        container_kwargs: Dict[str, Any] = {
            "image": image_uri,
            "environment": environment or {},
        }
        # Only set model_data_url when provided; some DLCs can work without it (e.g. HF_MODEL_ID).
        if model_data_url:
            container_kwargs["model_data_url"] = model_data_url
        model = sagemaker.CfnModel(
            self.stack,
            model_name,
            model_name=model_name,
            execution_role_arn=execution_role_arn,
            primary_container=sagemaker.CfnModel.ContainerDefinitionProperty(**container_kwargs),
        )
        self._tag(model, model_name, "AWS SageMaker")
        return model

    def create_sagemaker_serverless_endpoint(
        self,
        name: str,
        model_name: str,
        *,
        memory_mb: int = 4096,
        max_concurrency: int = 5,
    ) -> tuple[sagemaker.CfnEndpointConfig, sagemaker.CfnEndpoint]:
        endpoint_config_name = self.name_ctx.name(SERVICES.SAGEMAKER_ENDPOINT, f"{name}-cfg")[:63]
        endpoint_name = self.name_ctx.name(SERVICES.SAGEMAKER_ENDPOINT, name)[:63]

        endpoint_config = sagemaker.CfnEndpointConfig(
            self.stack,
            endpoint_config_name,
            endpoint_config_name=endpoint_config_name,
            production_variants=[
                sagemaker.CfnEndpointConfig.ProductionVariantProperty(
                    model_name=model_name,
                    variant_name="variant1",
                    serverless_config=sagemaker.CfnEndpointConfig.ServerlessConfigProperty(
                        memory_size_in_mb=memory_mb,
                        max_concurrency=max_concurrency,
                    ),
                )
            ],
        )
        self._tag(endpoint_config, endpoint_config_name, "AWS SageMaker")

        endpoint = sagemaker.CfnEndpoint(
            self.stack,
            endpoint_name,
            endpoint_name=endpoint_name,
            endpoint_config_name=endpoint_config.endpoint_config_name,
        )
        endpoint.add_dependency(endpoint_config)
        self._tag(endpoint, endpoint_name, "AWS SageMaker")

        return endpoint_config, endpoint
