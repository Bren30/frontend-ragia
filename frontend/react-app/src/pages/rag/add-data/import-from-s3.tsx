import {
  Button,
  Container,
  Form,
  Header,
  SpaceBetween,
  Table,
  Box,
  Flashbar,
  FlashbarProps,
} from "@cloudscape-design/components";
import { useContext, useEffect, useState } from "react";
import { AddDataData } from "./types";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Workspace } from "../../../API";
import { S3SourceFile } from "../../../common/api-client/s3-source-client";

export interface ImportFromS3Props {
  data: AddDataData;
  validate: () => boolean;
  selectedWorkspace?: Workspace;
}

export default function ImportFromS3(props: ImportFromS3Props) {
  const appContext = useContext(AppContext);
  const [files, setFiles] = useState<S3SourceFile[]>([]);
  const [selectedFiles, setSelectedFiles] = useState<S3SourceFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [flashbarItems, setFlashbarItems] = useState<
    FlashbarProps.MessageDefinition[]
  >([]);
  const [bucketConfigured, setBucketConfigured] = useState<boolean | null>(
    null
  );

  useEffect(() => {
    if (!appContext) return;

    const checkConfig = async () => {
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.s3Source.getBucketInfo();
        const configured =
          result.data?.getSourceBucketInfo?.configured ?? false;
        setBucketConfigured(configured);
      } catch (error) {
        console.error("Error checking S3 configuration:", error);
        setBucketConfigured(false);
      }
    };

    checkConfig();
  }, [appContext]);

  const loadFiles = async () => {
    if (!appContext) return;

    setLoading(true);
    const apiClient = new ApiClient(appContext);
    try {
      const result = await apiClient.s3Source.listFiles();
      const filesList = result.data?.listSourceS3Files?.files ?? [];
      setFiles(filesList);

      if (filesList.length === 0) {
        setFlashbarItems([
          {
            type: "info",
            content: "No files found in source S3 bucket",
            dismissible: true,
            onDismiss: () => setFlashbarItems([]),
          },
        ]);
      }
    } catch (error: any) {
      setFlashbarItems([
        {
          type: "error",
          content: `Error loading files: ${error.message || "Unknown error"}`,
          dismissible: true,
          onDismiss: () => setFlashbarItems([]),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleImport = async () => {
    if (!props.validate() || !appContext || !props.selectedWorkspace) return;

    if (selectedFiles.length === 0) {
      setFlashbarItems([
        {
          type: "warning",
          content: "Please select at least one file to import",
          dismissible: true,
          onDismiss: () => setFlashbarItems([]),
        },
      ]);
      return;
    }

    setImporting(true);
    const apiClient = new ApiClient(appContext);

    try {
      const fileKeys = selectedFiles.map((f) => f.key);
      const result = await apiClient.s3Source.importFiles(
        props.selectedWorkspace.id,
        fileKeys
      );

      const importResult = result.data?.importFromSourceS3;

      if (importResult) {
        const items: FlashbarProps.MessageDefinition[] = [];

        if (importResult.success > 0) {
          items.push({
            type: "success",
            content: `Successfully imported ${importResult.success} file(s)`,
            dismissible: true,
            onDismiss: () => setFlashbarItems([]),
          });
        }

        if (importResult.failed > 0) {
          items.push({
            type: "error",
            content: `Failed to import ${importResult.failed} file(s). Errors: ${importResult.errors.join(", ")}`,
            dismissible: true,
            onDismiss: () => setFlashbarItems([]),
          });
        }

        setFlashbarItems(items);
        setSelectedFiles([]);
      }
    } catch (error: any) {
      setFlashbarItems([
        {
          type: "error",
          content: `Import failed: ${error.message || "Unknown error"}`,
          dismissible: true,
          onDismiss: () => setFlashbarItems([]),
        },
      ]);
    } finally {
      setImporting(false);
    }
  };

  if (bucketConfigured === false) {
    return (
      <Container>
        <Flashbar
          items={[
            {
              type: "warning",
              content:
                "S3 source bucket is not configured. Please configure it in your deployment settings.",
            },
          ]}
        />
      </Container>
    );
  }

  return (
    <Form
      actions={
        <SpaceBetween direction="horizontal" size="xs">
          <Button
            variant="normal"
            onClick={loadFiles}
            loading={loading}
            disabled={!props.selectedWorkspace}
          >
            Load Files
          </Button>
          <Button
            variant="primary"
            onClick={handleImport}
            loading={importing}
            disabled={!props.selectedWorkspace || selectedFiles.length === 0}
          >
            Import Selected
          </Button>
        </SpaceBetween>
      }
    >
      <SpaceBetween size="l">
        <Container>
          <SpaceBetween size="l">
            <Header variant="h2">
              <span style={{ color: "black" }}>Import from Source S3 Bucket</span>
            </Header>

            {flashbarItems.length > 0 && <Flashbar items={flashbarItems} />}

            <Box>
              Click "Load Files" to see available documents in the source S3
              bucket.
            </Box>

            <Table
              columnDefinitions={[
                {
                  id: "name",
                  header: "File Name",
                  cell: (item: S3SourceFile) => item.name,
                  sortingField: "name",
                },
                {
                  id: "key",
                  header: "S3 Key",
                  cell: (item: S3SourceFile) => item.key,
                  sortingField: "key",
                },
              ]}
              items={files}
              loading={loading}
              loadingText="Loading files from S3..."
              selectedItems={selectedFiles}
              onSelectionChange={({ detail }) =>
                setSelectedFiles(detail.selectedItems)
              }
              selectionType="multi"
              trackBy="key"
              empty={
                <Box textAlign="center" color="inherit">
                  <b>No files</b>
                  <Box padding={{ bottom: "s" }} variant="p" color="inherit">
                    Click "Load Files" to retrieve files from S3
                  </Box>
                </Box>
              }
              header={
                <Header
                  counter={
                    selectedFiles.length > 0
                      ? `(${selectedFiles.length}/${files.length})`
                      : `(${files.length})`
                  }
                >
                  Available Files
                </Header>
              }
            />
          </SpaceBetween>
        </Container>
      </SpaceBetween>
    </Form>
  );
}
