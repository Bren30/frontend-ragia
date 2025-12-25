import { gql } from "graphql-tag";

export const LIST_WORKSPACES = gql`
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

export const GET_WORKSPACE = gql`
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

export const LIST_DOCUMENTS = gql`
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

export const CREATE_WORKSPACE = gql`
  mutation CreateWorkspace($input: CreateWorkspaceInput!) {
    createWorkspace(input: $input) {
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

export const PRESIGN_UPLOAD = gql`
  mutation PresignUpload($input: PresignUploadInput!) {
    presignUpload(input: $input) {
      uploadUrl
      bucket
      key
    }
  }
`;

export const START_REINDEX = gql`
  mutation StartReindex($input: StartReindexInput!) {
    startReindex(input: $input) {
      started
      workspace_id
    }
  }
`;

export const DELETE_DOCUMENT = gql`
  mutation DeleteDocument($workspace_id: ID!, $document_id: ID!) {
    deleteDocument(workspace_id: $workspace_id, document_id: $document_id)
  }
`;

export const DELETE_WORKSPACE = gql`
  mutation DeleteWorkspace($workspace_id: ID!) {
    deleteWorkspace(workspace_id: $workspace_id)
  }
`;

export const CREATE_SESSION = gql`
  mutation CreateSession($input: CreateSessionInput!) {
    createSession(input: $input) {
      session_id
      name
      created_at
      updated_at
    }
  }
`;

export const PUBLISH_MESSAGE = gql`
  mutation PublishMessage($input: PublishMessageInput!) {
    publishMessage(input: $input) {
      session_id
      role
      content
      chunk_id
      created_at
      done
    }
  }
`;

export const DELETE_SESSION = gql`
  mutation DeleteSession($session_id: ID!) {
    deleteSession(session_id: $session_id) {
      id
      deleted
    }
  }
`;

export const DELETE_USER_SESSIONS = gql`
  mutation DeleteUserSessions {
    deleteUserSessions {
      id
      deleted
    }
  }
`;

// File upload for chat attachments (schema pendiente en backend)
export const GET_UPLOAD_FILE_URL = gql`
  query GetUploadFileURL($input: GetUploadFileURLInput!) {
    getUploadFileURL(input: $input) {
      uploadUrl
      bucket
      key
    }
  }
`;

export const GET_FILE_URL = gql`
  query GetFileURL($input: GetFileURLInput!) {
    getFileURL(input: $input) {
      url
      bucket
      key
    }
  }
`;

export const GET_SESSION = gql`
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

export const CHAT = gql`
  mutation Chat($input: ChatInput!) {
    chat(input: $input) {
      status
      answer
      context {
        content
        document_id
        chunk_id
        score
      }
    }
  }
`;
