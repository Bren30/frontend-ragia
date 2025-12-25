import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AWS_EXPORTS_PATH = ROOT / "frontend" / "react-app" / "public" / "aws-exports.json"
CDK_CONTEXT_PATH = ROOT / "cdk.context.json"


def generate_config(args: argparse.Namespace) -> None:
    ctx = {
        "project": args.project,
        "env": args.env,
        "bedrock_region": args.region,
        "deploy_cross_encoder": args.deploy_cross_encoder,
    }
    with CDK_CONTEXT_PATH.open("w", encoding="utf-8") as f:
        json.dump(ctx, f, indent=2)
    print(f"Wrote {CDK_CONTEXT_PATH}")


def aws_exports(args: argparse.Namespace) -> None:
    if not args.endpoint or not args.user_pool_id or not args.user_pool_client_id:
        print("Missing required args: endpoint, user_pool_id, user_pool_client_id", file=sys.stderr)
        sys.exit(1)
    data = {
        "aws_project_region": args.region,
        "aws_cognito_region": args.region,
        "aws_user_pools_id": args.user_pool_id,
        "aws_user_pools_web_client_id": args.user_pool_client_id,
        "aws_appsync_graphqlEndpoint": args.endpoint,
        "aws_appsync_region": args.region,
        "aws_appsync_authenticationType": "AMAZON_COGNITO_USER_POOLS",
        "config": {
          "api_endpoint": args.endpoint,
          "websocket_endpoint": args.endpoint,
          "rag_enabled": True,
          "default_embeddings_model": args.embedding_model_id or "",
          "privateWebsite": True,
        },
    }
    AWS_EXPORTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with AWS_EXPORTS_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Wrote {AWS_EXPORTS_PATH}")


def preflight(_args: argparse.Namespace) -> None:
    missing = []
    layer_dir = ROOT / "artifacts" / "layers" / "pypdf2" / "python"
    if not layer_dir.exists() or not any(layer_dir.iterdir()):
        missing.append("PyPDF2 layer not populated (artifacts/layers/pypdf2/python)")
    if missing:
        print("Preflight failed:")
        for m in missing:
            print(f"- {m}")
        sys.exit(1)
    print("Preflight ok")


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate-config", help="Write cdk.context.json")
    gen.add_argument("--project", required=True)
    gen.add_argument("--env", required=True)
    gen.add_argument("--region", required=True)
    gen.add_argument("--deploy-cross-encoder", action="store_true")
    gen.set_defaults(func=generate_config)

    exp = sub.add_parser("aws-exports", help="Write aws-exports.json for frontend")
    exp.add_argument("--region", required=True)
    exp.add_argument("--endpoint", required=True, help="AppSync GraphQL endpoint")
    exp.add_argument("--user-pool-id", required=True)
    exp.add_argument("--user-pool-client-id", required=True)
    exp.add_argument("--embedding-model-id", default="")
    exp.set_defaults(func=aws_exports)

    pf = sub.add_parser("preflight", help="Check required assets")
    pf.set_defaults(func=preflight)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
