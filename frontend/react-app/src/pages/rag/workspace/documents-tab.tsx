import { Table, Header, SpaceBetween, Button } from "@cloudscape-design/components";
import { useEffect, useState } from "react";
import { RagDocumentType } from "../../../common/types";
import { TableEmptyState } from "../../../components/table-empty-state";
import { Document } from "../../../API";
import { API, graphqlOperation } from "aws-amplify";
import { DELETE_DOCUMENT, LIST_DOCUMENTS } from "../../../graphql/operations";

export interface DocumentsTabProps {
  workspaceId?: string;
  documentType: RagDocumentType;
  showAddActions?: boolean;
  documents?: Document[];
  refreshDocuments?: () => Promise<void>;
}

export default function DocumentsTab(props: DocumentsTabProps) {
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<Document[]>(props.documents ?? []);
  const showAddActions = props.showAddActions !== false;

  const refreshPage = async () => {
    if (!props.workspaceId) return;
    setLoading(true);
    try {
      const resp = (await API.graphql(
        graphqlOperation(LIST_DOCUMENTS, { workspace_id: props.workspaceId })
      )) as { data?: { listDocuments: Document[] } };
      setItems(resp.data?.listDocuments ?? []);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (props.documents && props.documents.length >= 0) {
      setItems(props.documents);
      setLoading(false);
    } else {
      refreshPage();
    }
  }, [props.documents]);

  const handleDelete = async (documentId: string) => {
    if (!props.workspaceId) return;
    try {
      await API.graphql(
        graphqlOperation(DELETE_DOCUMENT, {
          workspace_id: props.workspaceId,
          document_id: documentId,
        })
      );
      if (props.refreshDocuments) {
        await props.refreshDocuments();
      } else {
        await refreshPage();
      }
    } catch (err) {
      console.error(err);
    }
  };

  const columnDefinitions = [
    {
      id: "document_id",
      header: "Document",
      cell: (item: Document) => item.document_id ?? "-",
      isRowHeader: true,
    },
    {
      id: "status",
      header: "Status",
      cell: (item: Document) => item.status ?? "-",
    },
    {
      id: "chunk_count",
      header: "Chunks",
      cell: (item: Document) => item.chunk_count ?? 0,
    },
    {
      id: "actions",
      header: "Actions",
      cell: (item: Document) => (
        <Button
          iconName="delete-marker"
          variant="icon"
          onClick={() => handleDelete(item.document_id)}
        />
      ),
    },
  ];

  const typeStr = ragDocumentTypeToString(props.documentType);
  const typeTitleStr = ragDocumentTypeToTitleString(props.documentType);
  const typeAddStr = ragDocumentTypeToAddString(props.documentType);

  return (
    <>
      <Table
        loading={loading}
        loadingText={`Loading ${typeStr}s`}
        columnDefinitions={columnDefinitions}
        items={items}
        header={
          <Header
            actions={
              <SpaceBetween direction="horizontal" size="xs">
                <Button iconName="refresh" onClick={refreshPage} />
              </SpaceBetween>
            }
            description="Please expect a delay for your changes to be reflected. Press the refresh button to see the latest changes."
          >
            {typeTitleStr}
          </Header>
        }
        empty={
          <TableEmptyState
            resourceName={typeStr}
            createHref={
              showAddActions
                ? `/rag/workspaces/add-data?workspaceId=${props.workspaceId}&tab=${props.documentType}`
                : undefined
            }
            createText={showAddActions ? typeAddStr : undefined}
          />
        }
      />
    </>
  );
}

function ragDocumentTypeToString(type: RagDocumentType) {
  switch (type) {
    case "file":
      return "File";
    case "text":
      return "Text";
    case "qna":
      return "Q&A";
    case "website":
      return "Website";
    case "rssfeed":
      return "RSS Feed";
    case "rsspost":
      return "RSS Post";
  }
}

function ragDocumentTypeToTitleString(type: RagDocumentType) {
  switch (type) {
    case "file":
      return "Files";
    case "text":
      return "Texts";
    case "qna":
      return "Q&As";
    case "website":
      return "Websites";
    case "rssfeed":
      return "RSS Feeds";
    case "rsspost":
      return "RSS Posts";
  }
}

function ragDocumentTypeToAddString(type: RagDocumentType) {
  switch (type) {
    case "file":
      return "Upload files";
    case "text":
      return "Add texts";
    case "qna":
      return "Add Q&A";
    case "website":
      return "Crawl website";
    case "rssfeed":
      return "Subcribe to RSS Feed";
    case "rsspost":
      return "Add RSS Post";
  }
}
