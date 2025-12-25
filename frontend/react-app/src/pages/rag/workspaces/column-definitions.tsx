import { StatusIndicator, TableProps } from "@cloudscape-design/components";
import RouterLink from "../../../components/wrappers/router-link";
import { Workspace } from "../../../API";

export const WorkspacesColumnDefinitions: TableProps.ColumnDefinition<Workspace>[] =
  [
    {
      id: "name",
      header: "Name",
      sortingField: "name",
      cell: (item: Workspace) => (
        <RouterLink href={`/rag/workspaces/${item.workspace_id}`}>
          {item.name}
        </RouterLink>
      ),
      isRowHeader: true,
    },
    {
      id: "workspace_id",
      header: "Workspace ID",
      sortingField: "workspace_id",
      cell: (item: Workspace) => item.workspace_id,
    },
    {
      id: "metric",
      header: "Metric",
      sortingField: "metric",
      cell: (item: Workspace) => item.metric ?? "-",
    },
    {
      id: "hybrid",
      header: "Hybrid",
      sortingField: "hybrid",
      cell: (item: Workspace) =>
        item.hybrid ? (
          <StatusIndicator type="success">Yes</StatusIndicator>
        ) : (
          <StatusIndicator type="stopped">No</StatusIndicator>
        ),
    },
    {
      id: "language",
      header: "Language",
      sortingField: "language",
      cell: (item: Workspace) => item.language ?? "-",
    },
  ];
