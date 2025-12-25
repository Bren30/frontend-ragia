export type Maybe<T> = T | null;
export type InputMaybe<T> = Maybe<T>;
export type Exact<T extends { [key: string]: unknown }> = { [K in keyof T]: T[K] };
export type MakeOptional<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]?: Maybe<T[SubKey]> };
export type MakeMaybe<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]: Maybe<T[SubKey]> };
export type MakeEmpty<T extends { [key: string]: unknown }, K extends keyof T> = { [_ in K]?: never };
export type Incremental<T> = T | { [P in keyof T]?: P extends ' $fragmentName' | '__typename' ? T[P] : never };
/** All built-in and custom scalars, mapped to their actual values */
export type Scalars = {
  ID: { input: string; output: string; }
  String: { input: string; output: string; }
  Boolean: { input: boolean; output: boolean; }
  Int: { input: number; output: number; }
  Float: { input: number; output: number; }
};

export type ChatChunk = {
  __typename?: 'ChatChunk';
  chunk_id?: Maybe<Scalars['String']['output']>;
  content?: Maybe<Scalars['String']['output']>;
  document_id?: Maybe<Scalars['String']['output']>;
  score?: Maybe<Scalars['Float']['output']>;
};

export type ChatInput = {
  question: Scalars['String']['input'];
  rerank?: InputMaybe<Scalars['Boolean']['input']>;
  topK?: InputMaybe<Scalars['Int']['input']>;
  workspace_id?: InputMaybe<Scalars['ID']['input']>;
};

export type ChatResponse = {
  __typename?: 'ChatResponse';
  answer?: Maybe<Scalars['String']['output']>;
  context?: Maybe<Array<ChatChunk>>;
  status?: Maybe<Scalars['String']['output']>;
};

export type CreateWorkspaceInput = {
  chunk_overlap?: InputMaybe<Scalars['Int']['input']>;
  chunk_size?: InputMaybe<Scalars['Int']['input']>;
  hybrid?: InputMaybe<Scalars['Boolean']['input']>;
  language?: InputMaybe<Scalars['String']['input']>;
  metric?: InputMaybe<Scalars['String']['input']>;
  name?: InputMaybe<Scalars['String']['input']>;
  vector_store?: InputMaybe<Scalars['String']['input']>;
  workspace_id: Scalars['ID']['input'];
};

export type Document = {
  __typename?: 'Document';
  chunk_count?: Maybe<Scalars['Int']['output']>;
  document_id: Scalars['ID']['output'];
  document_type?: Maybe<Scalars['String']['output']>;
  status?: Maybe<Scalars['String']['output']>;
  workspace_id: Scalars['ID']['output'];
};

export type DocumentInput = {
  bucket?: InputMaybe<Scalars['String']['input']>;
  key?: InputMaybe<Scalars['String']['input']>;
  messageId?: InputMaybe<Scalars['String']['input']>;
  workspace_id?: InputMaybe<Scalars['ID']['input']>;
};

export type Mutation = {
  __typename?: 'Mutation';
  chat?: Maybe<ChatResponse>;
  createWorkspace?: Maybe<Workspace>;
  deleteDocument?: Maybe<Scalars['Boolean']['output']>;
  deleteWorkspace?: Maybe<Scalars['Boolean']['output']>;
  presignUpload?: Maybe<PresignUploadResponse>;
  startReindex?: Maybe<StartReindexResponse>;
};


export type MutationChatArgs = {
  input: ChatInput;
};


export type MutationCreateWorkspaceArgs = {
  input: CreateWorkspaceInput;
};


export type MutationDeleteDocumentArgs = {
  document_id: Scalars['ID']['input'];
  workspace_id: Scalars['ID']['input'];
};


export type MutationDeleteWorkspaceArgs = {
  workspace_id: Scalars['ID']['input'];
};


export type MutationPresignUploadArgs = {
  input: PresignUploadInput;
};


export type MutationStartReindexArgs = {
  input: StartReindexInput;
};

export type PresignUploadInput = {
  filename: Scalars['String']['input'];
  workspace_id: Scalars['ID']['input'];
};

export type PresignUploadResponse = {
  __typename?: 'PresignUploadResponse';
  bucket: Scalars['String']['output'];
  key: Scalars['String']['output'];
  uploadUrl: Scalars['String']['output'];
};

export type Query = {
  __typename?: 'Query';
  getWorkspace?: Maybe<Workspace>;
  listDocuments: Array<Document>;
  listWorkspaces: Array<Workspace>;
};


export type QueryGetWorkspaceArgs = {
  workspace_id: Scalars['ID']['input'];
};


export type QueryListDocumentsArgs = {
  workspace_id: Scalars['ID']['input'];
};

export type StartReindexInput = {
  documents?: InputMaybe<Array<DocumentInput>>;
  workspace_id: Scalars['ID']['input'];
};

export type StartReindexResponse = {
  __typename?: 'StartReindexResponse';
  started: Scalars['Boolean']['output'];
  workspace_id: Scalars['ID']['output'];
};

export type Workspace = {
  __typename?: 'Workspace';
  chunk_overlap?: Maybe<Scalars['Int']['output']>;
  chunk_size?: Maybe<Scalars['Int']['output']>;
  hybrid?: Maybe<Scalars['Boolean']['output']>;
  language?: Maybe<Scalars['String']['output']>;
  metric?: Maybe<Scalars['String']['output']>;
  name?: Maybe<Scalars['String']['output']>;
  vector_store?: Maybe<Scalars['String']['output']>;
  workspace_id: Scalars['ID']['output'];
};

export type CreateWorkspaceMutationVariables = Exact<{
  input: CreateWorkspaceInput;
}>;


export type CreateWorkspaceMutation = { __typename?: 'Mutation', createWorkspace?: { __typename?: 'Workspace', workspace_id: string, name?: string | null, language?: string | null, metric?: string | null, hybrid?: boolean | null, chunk_size?: number | null, chunk_overlap?: number | null, vector_store?: string | null } | null };

export type DeleteWorkspaceMutationVariables = Exact<{
  workspace_id: Scalars['ID']['input'];
}>;


export type DeleteWorkspaceMutation = { __typename?: 'Mutation', deleteWorkspace?: boolean | null };

export type DeleteDocumentMutationVariables = Exact<{
  workspace_id: Scalars['ID']['input'];
  document_id: Scalars['ID']['input'];
}>;


export type DeleteDocumentMutation = { __typename?: 'Mutation', deleteDocument?: boolean | null };

export type PresignUploadMutationVariables = Exact<{
  input: PresignUploadInput;
}>;


export type PresignUploadMutation = { __typename?: 'Mutation', presignUpload?: { __typename?: 'PresignUploadResponse', uploadUrl: string, bucket: string, key: string } | null };

export type StartReindexMutationVariables = Exact<{
  input: StartReindexInput;
}>;


export type StartReindexMutation = { __typename?: 'Mutation', startReindex?: { __typename?: 'StartReindexResponse', started: boolean, workspace_id: string } | null };

export type ChatMutationVariables = Exact<{
  input: ChatInput;
}>;


export type ChatMutation = { __typename?: 'Mutation', chat?: { __typename?: 'ChatResponse', status?: string | null, answer?: string | null, context?: Array<{ __typename?: 'ChatChunk', content?: string | null, document_id?: string | null, chunk_id?: string | null, score?: number | null }> | null } | null };

export type ListWorkspacesQueryVariables = Exact<{ [key: string]: never; }>;


export type ListWorkspacesQuery = { __typename?: 'Query', listWorkspaces: Array<{ __typename?: 'Workspace', workspace_id: string, name?: string | null, language?: string | null, metric?: string | null, hybrid?: boolean | null, chunk_size?: number | null, chunk_overlap?: number | null, vector_store?: string | null }> };

export type GetWorkspaceQueryVariables = Exact<{
  workspace_id: Scalars['ID']['input'];
}>;


export type GetWorkspaceQuery = { __typename?: 'Query', getWorkspace?: { __typename?: 'Workspace', workspace_id: string, name?: string | null, language?: string | null, metric?: string | null, hybrid?: boolean | null, chunk_size?: number | null, chunk_overlap?: number | null, vector_store?: string | null } | null };

export type ListDocumentsQueryVariables = Exact<{
  workspace_id: Scalars['ID']['input'];
}>;


export type ListDocumentsQuery = { __typename?: 'Query', listDocuments: Array<{ __typename?: 'Document', document_id: string, workspace_id: string, status?: string | null, chunk_count?: number | null, document_type?: string | null }> };

export type DummyListModelsQueryVariables = Exact<{ [key: string]: never; }>;


export type DummyListModelsQuery = { __typename?: 'Query', listWorkspaces: Array<{ __typename?: 'Workspace', workspace_id: string }> };
