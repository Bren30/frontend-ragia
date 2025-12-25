import { gql } from "graphql-tag";

// Supported mutations
export const createWorkspace = gql`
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

export const deleteWorkspace = gql`
  mutation DeleteWorkspace($workspace_id: ID!) {
    deleteWorkspace(workspace_id: $workspace_id)
  }
`;

export const deleteDocument = gql`
  mutation DeleteDocument($workspace_id: ID!, $document_id: ID!) {
    deleteDocument(workspace_id: $workspace_id, document_id: $document_id)
  }
`;

export const presignUpload = gql`
  mutation PresignUpload($input: PresignUploadInput!) {
    presignUpload(input: $input) {
      uploadUrl
      bucket
      key
    }
  }
`;

export const startReindex = gql`
  mutation StartReindex($input: StartReindexInput!) {
    startReindex(input: $input) {
      started
      workspace_id
    }
  }
`;

export const chat = gql`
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

export const createSession = gql`
  mutation CreateSession($input: CreateSessionInput!) {
    createSession(input: $input) {
      session_id
      name
      created_at
      updated_at
    }
  }
`;

export const deleteSession = gql`
  mutation DeleteSession($session_id: ID!) {
    deleteSession(session_id: $session_id) {
      id
      deleted
    }
  }
`;

export const deleteUserSessions = gql`
  mutation DeleteUserSessions {
    deleteUserSessions {
      id
      deleted
    }
  }
`;

export const publishMessage = gql`
  mutation PublishMessage($input: PublishMessageInput!) {
    publishMessage(input: $input) {
      session_id
      content
      role
      chunk_id
      created_at
      done
    }
  }
`;

// Placeholders for legacy imports
export const createAuroraWorkspace = createWorkspace;
export const createKendraWorkspace = createWorkspace;
export const createOpenSearchWorkspace = createWorkspace;
export const createBedrockKBWorkspace = createWorkspace;
export const deleteWorkspaceMutation = deleteWorkspace;
