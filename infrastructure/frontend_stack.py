from typing import Any, Dict

import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_s3 as s3,
)
from constructs import Construct

from artifacts.name_helper import make_name
from config.defaults import FrontendConfig, ProjectConfig


class FrontendStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        project: ProjectConfig,
        config: FrontendConfig,
        core_outputs: Dict[str, Any],
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.outputs: Dict[str, Any] = {}

        # -----------------------
        # Static site storage
        # -----------------------
        site_bucket_name = make_name(project.project, project.environment, "front", ["site"])
        site_bucket = s3.Bucket(
            self,
            "FrontendBucket",
            bucket_name=site_bucket_name,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=cdk.RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # -----------------------
        # CDN distribution
        # -----------------------
        oai = cloudfront.OriginAccessIdentity(self, "FrontendOAI")

        distribution = cloudfront.Distribution(
            self,
            "FrontendDistribution",
            default_root_object="index.html",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3Origin(site_bucket, origin_access_identity=oai),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            ),
            # SPA fallback for client-side routes.
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403,
                    ttl=cdk.Duration.minutes(5),
                    response_http_status=200,
                    response_page_path="/index.html",
                ),
                cloudfront.ErrorResponse(
                    http_status=404,
                    ttl=cdk.Duration.minutes(5),
                    response_http_status=200,
                    response_page_path="/index.html",
                ),
            ],
        )

        site_bucket.grant_read(oai.grant_principal)

        api_endpoint = core_outputs.get("core_api_endpoint", "")
        user_pool_id = core_outputs.get("user_pool_id", "")
        user_pool_client_id = core_outputs.get("user_pool_client_id", "")

        # -----------------------
        # Outputs
        # -----------------------
        self.outputs.update(
            {
                "frontend_bucket": site_bucket.bucket_name,
                "cloudfront_domain": distribution.domain_name,
                "core_api_endpoint": api_endpoint,
                "user_pool_id": user_pool_id,
                "user_pool_client_id": user_pool_client_id,
            }
        )

        cdk.CfnOutput(self, "FrontendBucketName", value=site_bucket.bucket_name)
        cdk.CfnOutput(self, "FrontendDistributionDomain", value=distribution.domain_name)
        cdk.CfnOutput(self, "FrontendDistributionId", value=distribution.distribution_id)
