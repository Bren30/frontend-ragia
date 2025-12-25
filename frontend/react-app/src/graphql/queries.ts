import { gql } from "graphql-tag";

// Basic queries supported by the current backend
export const listWorkspaces = gql`
  query ListWorkspaces {
    listWorkspaces {
      workspace_id
      name
      language
      metric
      hybrid
      chunk_size
      chunk_overlap
      vector_store
    }
  }
`;

export const getWorkspace = gql`
  query GetWorkspace($workspace_id: ID!) {
    getWorkspace(workspace_id: $workspace_id) {
      workspace_id
      name
      language
      metric
      hybrid
      chunk_size
      chunk_overlap
      vector_store
    }
  }
`;

export const listDocuments = gql`
  query ListDocuments($workspace_id: ID!) {
    listDocuments(workspace_id: $workspace_id) {
      document_id
      workspace_id
      status
      chunk_count
      document_type
    }
  }
`;

// Placeholders for legacy imports (not supported in current backend)
export const listModels = gql`
  query DummyListModels {
    listWorkspaces {
      workspace_id
    }
  }
`;
export const listRagEngines = listModels;
export const listRoles = listModels;
export const listBedrockKnowledgeBases = listModels;
export const listKendraIndexes = listModels;
export const isKendraDataSynching = listModels;
export const performSemanticSearch = listModels;
export const listApplications = listModels;
export const getApplication = listModels;
export const listCrossEncoders = listModels;
export const rankPassages = listModels;
export const checkHealth = listModels;
export const getWorkspaceById = getWorkspace;

// Sessions + file URL helpers (backend schema pendiente)
export const listSessions = gql`
  query ListSessions {
    listSessions {
      session_id
      name
      created_at
      updated_at
    }
  }
`;

export const getSession = gql`
  query GetSession($session_id: ID!) {
    getSession(session_id: $session_id) {
      session_id
      name
      created_at
      updated_at
      messages {
        role
        content
        created_at
        chunk_id
        done
      }
    }
  }
`;

export const getUploadFileURL = gql`
  query GetUploadFileURL($input: GetUploadFileURLInput!) {
    getUploadFileURL(input: $input) {
      uploadUrl
      bucket
      key
    }
  }
`;

export const getFileURL = gql`
  query GetFileURL($input: GetFileURLInput!) {
    getFileURL(input: $input) {
      url
      bucket
      key
    }
  }
`;
