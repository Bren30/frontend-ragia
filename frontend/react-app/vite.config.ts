import { defineConfig } from "vite";
import fs from "fs";
import path from "path";
import react from "@vitejs/plugin-react";

const isDev = process.env.NODE_ENV === "development";

// https://vitejs.dev/config/
export default defineConfig({
  define: {
    "process.env": {},
    // Prevents replacing global in the import strings.
    global: isDev ? {} : "global",
  },
  plugins: [
    isDev && {
      name: "aws-exports",
      writeBundle() {
        const outputPath = path.resolve("public/aws-exports.json");

        // Write the modified JSON data to the public folder
        fs.writeFileSync(
          outputPath,
          JSON.stringify(
            {
              aws_project_region: process.env.AWS_PROJECT_REGION,
              aws_cognito_region: process.env.AWS_COGNITO_REGION,
              aws_user_pools_id: process.env.AWS_USER_POOLS_ID,
              aws_user_pools_web_client_id:
                process.env.AWS_USER_POOLS_WEB_CLIENT_ID,
              aws_appsync_graphqlEndpoint: process.env.APP_SYNC_GRAPHQL_ENDPOINT,
              aws_appsync_region: process.env.AWS_PROJECT_REGION,
              aws_appsync_authenticationType: "AMAZON_COGNITO_USER_POOLS",
              config: {
                api_endpoint: process.env.APP_SYNC_GRAPHQL_ENDPOINT,
                websocket_endpoint: process.env.APP_SYNC_GRAPHQL_ENDPOINT,
                rag_enabled: ["T", "t", "true", "True", "TRUE", "1"].includes(
                  process.env.RAG_ENABLED
                ),
                default_embeddings_model: process.env.DEFAULT_EMBEDDINGS_MODEL,
                default_cross_encoder_model:
                  process.env.DEFAULT_CROSS_ENCODER_MODEL,
                privateWebsite: true,
              },
            },
            null,
            2
          ),
          "utf-8"
        );
      },
    },
    react(),
  ],
  server: {
    port: 3000,
  },
});
