import {
  Alert,
  Pagination,
  PropertyFilter,
  Table,
} from "@cloudscape-design/components";
import { useCollection } from "@cloudscape-design/collection-hooks";
import { useCallback, useEffect, useState } from "react";
import { TextHelper } from "../../../common/helpers/text-helper";
import { TableEmptyState } from "../../../components/table-empty-state";
import { TableNoMatchState } from "../../../components/table-no-match-state";
import { WorkspacesPageHeader } from "./workspaces-page-header";
import { PropertyFilterI18nStrings } from "../../../common/i18n/property-filter-i18n-strings";
import { WorkspacesColumnDefinitions } from "./column-definitions";
import { Workspace } from "../../../API";
import { WorkspaceColumnFilteringProperties } from "./workspace-filter-properties";
import "./workspaces.css";
import { API, graphqlOperation } from "aws-amplify";
import { LIST_WORKSPACES } from "../../../graphql/operations";

export default function WorkspacesTable() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const {
    items,
    actions,
    filteredItemsCount,
    collectionProps,
    paginationProps,
    propertyFilterProps,
  } = useCollection(workspaces, {
    propertyFiltering: {
      filteringProperties: WorkspaceColumnFilteringProperties,
      empty: (
        <TableEmptyState
          resourceName="Workspace"
          createHref={undefined}
        />
      ),
      noMatch: (
        <TableNoMatchState
          onClearFilter={() => {
            actions.setPropertyFiltering({ tokens: [], operation: "and" });
          }}
        />
      ),
    },
    pagination: { pageSize: 50 },
    sorting: {
      defaultState: {
        sortingColumn: WorkspacesColumnDefinitions[4],
        isDescending: true,
      },
    },
    selection: {},
  });

  const getWorkspaces = useCallback(async () => {
    try {
      setGlobalError(undefined);
      const result = (await API.graphql(
        graphqlOperation(LIST_WORKSPACES)
      )) as { data?: { listWorkspaces: Workspace[] } };
      setWorkspaces(result.data?.listWorkspaces ?? []);
    } catch (error) {
      console.error(error);
      setGlobalError("Unable to load the workspaces.");
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    getWorkspaces();
  }, [getWorkspaces]);

  return (
    <div className="workspaces-container">
      {globalError && (
        <Alert
          statusIconAriaLabel="Error"
          type="error"
          header="Unable to load the workspaces."
        >
          {globalError}
        </Alert>
      )}
      <Table
        {...collectionProps}
        items={items}
        columnDefinitions={WorkspacesColumnDefinitions}
        selectionType="single"
        variant="full-page"
        stickyHeader={true}
        resizableColumns={true}
        header={
          <WorkspacesPageHeader
            selectedWorkspaces={collectionProps.selectedItems ?? []}
            getWorkspaces={getWorkspaces}
            counter={
              loading
                ? undefined
                : TextHelper.getHeaderCounterText(
                    workspaces,
                    collectionProps.selectedItems
                  )
            }
          />
        }
        loading={loading}
        loadingText="Loading Workspaces"
        filter={
          <PropertyFilter
            {...propertyFilterProps}
            i18nStrings={PropertyFilterI18nStrings}
            filteringPlaceholder={"Filter Workspaces"}
            countText={TextHelper.getTextFilterCounterText(filteredItemsCount)}
            expandToViewport={true}
          />
        }
        pagination={<Pagination {...paginationProps} />}
      />
    </div>
  );
}
