import { API } from "aws-amplify";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";

export interface S3SourceFile {
  key: string;
  name: string;
  bucket: string;
}

export interface S3FilesResult {
  files: S3SourceFile[];
  count: number;
}

export interface S3ImportResult {
  success: number;
  failed: number;
  imported_files: string[];
  errors: string[];
}

export interface S3BucketInfo {
  source_bucket: string;
  upload_bucket: string;
  configured: boolean;
}

const listSourceS3Files = `
  query ListSourceS3Files($prefix: String) {
    listSourceS3Files(prefix: $prefix) {
      files {
        key
        name
        bucket
      }
      count
    }
  }
`;

const importFromSourceS3 = `
  mutation ImportFromSourceS3($workspaceId: String!, $fileKeys: [String!]!) {
    importFromSourceS3(workspaceId: $workspaceId, fileKeys: $fileKeys) {
      success
      failed
      imported_files
      errors
    }
  }
`;

const getSourceBucketInfo = `
  query GetSourceBucketInfo {
    getSourceBucketInfo {
      source_bucket
      upload_bucket
      configured
    }
  }
`;

export class S3SourceClient {
  async listFiles(prefix?: string): Promise<GraphQLResult<GraphQLQuery<{ listSourceS3Files: S3FilesResult }>>> {
    const result = await API.graphql<GraphQLQuery<{ listSourceS3Files: S3FilesResult }>>({
      query: listSourceS3Files,
      variables: { prefix: prefix || "" },
    });
    return result;
  }

  async importFiles(workspaceId: string, fileKeys: string[]): Promise<GraphQLResult<GraphQLQuery<{ importFromSourceS3: S3ImportResult }>>> {
    const result = await API.graphql<GraphQLQuery<{ importFromSourceS3: S3ImportResult }>>({
      query: importFromSourceS3,
      variables: { workspaceId, fileKeys },
    });
    return result;
  }

  async getBucketInfo(): Promise<GraphQLResult<GraphQLQuery<{ getSourceBucketInfo: S3BucketInfo }>>> {
    const result = await API.graphql<GraphQLQuery<{ getSourceBucketInfo: S3BucketInfo }>>({
      query: getSourceBucketInfo,
    });
    return result;
  }
}
