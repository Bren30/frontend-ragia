import {
  SideNavigation,
  SideNavigationProps,
} from "@cloudscape-design/components";
import useOnFollow from "../common/hooks/use-on-follow";
import { useNavigationPanelState } from "../common/hooks/use-navigation-panel-state";
import { AppContext } from "../common/app-context";
import { useContext, useState } from "react";
import { CHATBOT_NAME } from "../common/constants";

export default function NavigationPanel() {
  const appContext = useContext(AppContext);
  const onFollow = useOnFollow();
  const [navigationPanelState, setNavigationPanelState] =
    useNavigationPanelState();
  const [items] = useState<SideNavigationProps.Item[]>(() => {
    const baseItems: SideNavigationProps.Item[] = [];

    // Chat section
    baseItems.push({
      type: "section",
      text: "Chatbot",
      items: [
        { type: "link", text: "Playground", href: "/chatbot/playground" },
        { type: "link", text: "Sessions", href: "/chatbot/sessions" },
        { type: "link", text: "Multichat", href: "/chatbot/multichat" },
        { type: "link", text: "Models", href: "/chatbot/models" },
      ],
    });

    // RAG section (Workspaces + placeholders)
    if (appContext?.config.rag_enabled) {
      baseItems.push({
        type: "section",
        text: "Retrieval-Augmented Generation (RAG)",
        items: [
          { type: "link", text: "Dashboard", href: "/rag/dashboard" },
          { type: "link", text: "Engines", href: "/rag/engines" },
          { type: "link", text: "Embeddings", href: "/rag/embeddings" },
          { type: "link", text: "Cross Encoders", href: "/rag/cross-encoders" },
          { type: "link", text: "Semantic Search", href: "/rag/semantic-search" },
          { type: "link", text: "Workspaces", href: "/rag/workspaces" },
        ],
      });
    }

    return baseItems;
  });

  const onChange = ({
    detail,
  }: {
    detail: SideNavigationProps.ChangeDetail;
  }) => {
    const sectionIndex = items.indexOf(detail.item);
    setNavigationPanelState({
      collapsedSections: {
        ...navigationPanelState.collapsedSections,
        [sectionIndex]: !detail.expanded,
      },
    });
  };

  return (
    <SideNavigation
      onFollow={onFollow}
      onChange={onChange}
      header={{ href: "/", text: CHATBOT_NAME }}
      items={items.map((value, idx) => {
        if (value.type === "section") {
          const collapsed =
            navigationPanelState.collapsedSections?.[idx] === true;
          value.defaultExpanded = !collapsed;
        }

        return value;
      })}
    />
  );
}
