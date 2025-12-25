# Deployment (quick start)

Este repo ya esta refactorizado en tres stacks (Rag/Core/Front). Para un usuario nuevo:

## 1) Prerrequisitos locales
- Node 18+, npm.
- Python 3.11.
- AWS CLI configurado (`aws configure`).
- CDK v2 (`npm i -g aws-cdk`).

## 2) Instalar dependencias
- Infra (Python CDK):
```bash
cd infrastructure
pip install -r requirements.txt
```
- Frontend:
```bash
cd frontend/react-app
npm install
```

## 3) Capas Lambda requeridas
Prepara las capas para PyPDF2 (ingesta de PDF) y los clientes de OpenSearch (usados por ingestion/procesamiento/chat):
```bash
mkdir -p artifacts/layers/pypdf2/python \
        artifacts/layers/opensearchpy/python \
        artifacts/layers/requests_aws4auth/python
pip install PyPDF2 -t artifacts/layers/pypdf2/python
pip install opensearch-py -t artifacts/layers/opensearchpy/python
pip install requests-aws4auth -t artifacts/layers/requests_aws4auth/python
python cli/cli.py preflight   # valida PyPDF2; revisa manualmente las otras dos carpetas
```

## 4) Configurar contexto CDK
Genera `cdk.context.json` (ajusta project/env/region; CrossEncoder opcional):
```bash
python cli/cli.py generate-config \
  --project myproj --env dev --region us-east-1 \
  --deploy-cross-encoder
```
Si necesitas personalizar modelos o el vector store, edita `cdk.context.json` (llaves soportadas: `generation_model_id`, `embedding_model_id`, `bedrock_region`, `vector_store`) o exporta las env vars equivalentes antes de `cdk deploy`.

## 5) Despliegue (orden Rag -> Core -> Front)
```bash
cd infrastructure
cdk bootstrap   # una sola vez por cuenta/region
cdk deploy BackendStack
cdk deploy FrontendStack
```
Toma nota de los outputs: endpoint GraphQL, UserPoolId, UserPoolClientId, dominio de CloudFront y buckets.

## 6) aws-exports para el frontend
Genera `frontend/react-app/public/aws-exports.json` con los outputs anteriores:
```bash
cd ..
python cli/cli.py aws-exports \
  --region us-east-1 \
  --endpoint https://<appsync>.appsync-api.us-east-1.amazonaws.com/graphql \
  --user-pool-id <pool_id> \
  --user-pool-client-id <client_id> \
  --embedding-model-id amazon.titan-embed-text-v2:0
```

## 7) Build y publicacion del frontend
```bash
cd frontend/react-app
npm run build
# Sube el contenido de dist/ al bucket del FrontendStack (origen CloudFront)
aws s3 sync dist/ s3://<frontend_bucket>/ --delete
```

## 8) Probar flujos
- Crear workspace (mutacion AppSync `createWorkspace` o UI).
- `presignUpload` -> subir archivos (S3) -> `startReindex` -> verificar en Dynamo/OpenSearch.
- `runChat` con y sin `workspace_id` (mutacion AppSync o UI).

## Notas
- Modelos por defecto: `amazon.titan-embed-text-v2:0` (embeddings), `amazon.nova-pro-v1:0` (LLM). Puedes ajustarlos en `cdk.context.json` o con env vars antes del deploy.
- CrossEncoder opcional: `--deploy-cross-encoder` crea un endpoint serverless con la imagen HF de us-east-1 (publica la imagen en otra region o desactivalo).
- Vector store por defecto: OpenSearch Serverless. Si lo cambias a otro valor en el contexto, asegurate de provisionar el backend correspondiente.