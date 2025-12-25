import {
  Alert,
  BreadcrumbGroup,
  Button,
  ColumnLayout,
  Container,
  ContentLayout,
  FormField,
  Header,
  Input,
  SpaceBetween,
  StatusIndicator,
  Tabs,
} from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { CHATBOT_NAME } from "../../../common/constants";
import { Document, PresignUploadResponse, Workspace } from "../../../API";
import DocumentsTab from "./documents-tab";
import "../dashboard/dashboard-header.css";
import { API, graphqlOperation } from "aws-amplify";
import { Utils } from "../../../common/utils";
import {
  GET_WORKSPACE,
  LIST_DOCUMENTS,
  PRESIGN_UPLOAD,
  START_REINDEX,
} from "../../../graphql/operations";

export default function WorkspaceDetail() {
  const navigate = useNavigate();
  const onFollow = useOnFollow();
  const { workspaceId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState(searchParams.get("tab") || "file");
  const [loading, setLoading] = useState(true);
  const [workspace, setWorkspace] = useState<Workspace | undefined | null>(null);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [uploading, setUploading] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);

  const getWorkspace = useCallback(async () => {
    if (!workspaceId) return;

    try {
      setGlobalError(undefined);
      const result = (await API.graphql(
        graphqlOperation(GET_WORKSPACE, { workspace_id: workspaceId })
      )) as { data?: { getWorkspace?: Workspace } };
      if (!result.data?.getWorkspace) {
        navigate("/rag/workspaces");
        return;
      }
      setWorkspace(result.data.getWorkspace);
    } catch (error: any) {
      console.error(error);
      setGlobalError("Unable to load the workspace.");
    }
    setLoading(false);
  }, [navigate, workspaceId]);

  const loadDocuments = useCallback(async () => {
    if (!workspaceId) return;
    try {
      const resp = (await API.graphql(
        graphqlOperation(LIST_DOCUMENTS, { workspace_id: workspaceId })
      )) as { data?: { listDocuments: Document[] } };
      setDocuments(resp.data?.listDocuments ?? []);
    } catch (err) {
      console.error(err);
      setGlobalError("Unable to load documents.");
    }
  }, [workspaceId]);

  useEffect(() => {
    getWorkspace();
    loadDocuments();
  }, [getWorkspace, loadDocuments]);

  const handleUpload = async () => {
    if (!file || !workspaceId) return;
    setUploading(true);
    try {
      const presignResp = (await API.graphql(
        graphqlOperation(PRESIGN_UPLOAD, {
          input: {
            workspace_id: workspaceId,
            filename: file.name,
          },
        })
      )) as { data?: { presignUpload: PresignUploadResponse } };

      const presign = presignResp.data?.presignUpload;
      if (!presign) {
        setGlobalError("Upload URL could not be generated.");
        return;
      }

      await fetch(presign.uploadUrl, {
        method: "PUT",
        headers: { "Content-Type": file.type },
        body: file,
      });

      await API.graphql(
        graphqlOperation(START_REINDEX, {
          input: { workspace_id: workspaceId },
        })
      );
      setFile(null);
      await loadDocuments();
    } catch (err) {
      console.error(err);
      setGlobalError("Unable to upload the document.");
    } finally {
      setUploading(false);
    }
  };

  const tabs = [
    {
      label: "Files",
      id: "file",
      content: (
        <DocumentsTab
          workspaceId={workspaceId}
          documentType="file"
          showAddActions={false}
          documents={documents}
          refreshDocuments={loadDocuments}
        />
      ),
    },
  ];

  return (
    <BaseAppLayout
      contentType="cards"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
            {
              text: "RAG",
              href: "/rag",
            },
            {
              text: "Workspaces",
              href: "/rag/workspaces",
            },
            {
              text: workspace?.name || "",
              href: `/rag/workspaces/${workspace?.workspace_id}`,
            },
          ]}
        />
      }
      content={
        <ContentLayout
          header={
            <Header
              variant="h1"
              actions={
                <SpaceBetween direction="horizontal" size="xs">
                  <Button onClick={() => navigate("/rag/workspaces")}>
                    Back
                  </Button>
                </SpaceBetween>
              }
            >
              {loading ? (
                <StatusIndicator type="loading">Loading...</StatusIndicator>
              ) : (
                <span style={{ color: "black" }}>{workspace?.name}</span>
              )}
            </Header>
          }
        >
          <SpaceBetween size="l">
            {globalError && (
              <Alert
                statusIconAriaLabel="Error"
                type="error"
                header="Unable to load the workspace."
              >
                {globalError}
              </Alert>
            )}
            {workspace && (
              <Container
                header={<Header variant="h3">Workspace info</Header>}
              >
                <ColumnLayout columns={3}>
                  <FormField label="Workspace ID">
                    <Input value={workspace.workspace_id} readOnly />
                  </FormField>
                  <FormField label="Language">
                    <Input value={workspace.language ?? ""} readOnly />
                  </FormField>
                  <FormField label="Metric">
                    <Input value={workspace.metric ?? ""} readOnly />
                  </FormField>
                  <FormField label="Hybrid">
                    <Input value={workspace.hybrid ? "Yes" : "No"} readOnly />
                  </FormField>
                  <FormField label="Chunk size">
                    <Input value={`${workspace.chunk_size ?? ""}`} readOnly />
                  </FormField>
                  <FormField label="Chunk overlap">
                    <Input
                      value={`${workspace.chunk_overlap ?? ""}`}
                      readOnly
                    />
                  </FormField>
                  <FormField label="Vector store">
                    <Input value={workspace.vector_store ?? ""} readOnly />
                  </FormField>
                </ColumnLayout>
              </Container>
            )}
            {workspace && (
              <Container header={<Header variant="h3">Upload</Header>}>
                <SpaceBetween size="s">
                  <input
                    type="file"
                    accept=".pdf,.txt,.csv,.json"
                    onChange={(event) => {
                      const uploaded = event.target.files?.[0];
                      setFile(uploaded ?? null);
                    }}
                  />
                  <SpaceBetween direction="horizontal" size="xs">
                    <Button
                      onClick={() => {
                        if (workspaceId) {
                          API.graphql(
                            graphqlOperation(START_REINDEX, {
                              input: { workspace_id: workspaceId },
                            })
                          );
                        }
                      }}
                      disabled={!workspaceId}
                    >
                      Reprocess documents
                    </Button>
                    <Button
                      variant="primary"
                      onClick={handleUpload}
                      disabled={!file || !workspaceId}
                      loading={uploading}
                    >
                      Upload file
                    </Button>
                  </SpaceBetween>
                </SpaceBetween>
              </Container>
            )}
            {workspace && (
              <Tabs
                tabs={tabs}
                activeTabId={activeTab}
                onChange={({ detail: { activeTabId } }) => {
                  setActiveTab(activeTabId);
                  setSearchParams((current) => ({
                    ...Utils.urlSearchParamsToRecord(current),
                    tab: activeTabId,
                  }));
                }}
              />
            )}
          </SpaceBetween>
        </ContentLayout>
      }
    />
  );
}
