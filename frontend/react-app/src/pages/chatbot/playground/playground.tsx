import { useEffect, useMemo, useRef, useState } from "react";
import { API, graphqlOperation } from "aws-amplify";
import {
  Alert,
  Box,
  Button,
  ContentLayout,
  Container,
  FormField,
  HelpPanel,
  Header,
  Select,
  SelectProps,
  SpaceBetween,
  Spinner,
  Textarea,
} from "@cloudscape-design/components";
import BaseAppLayout from "../../../components/base-app-layout";
import { CHAT, CREATE_SESSION, LIST_WORKSPACES, PUBLISH_MESSAGE } from "../../../graphql/operations";
import { RECEIVE_MESSAGES } from "../../../graphql/subscriptions";
import { ChatChunk, ChatResponse, Workspace } from "../../../API";
import { GraphQLSubscription } from "@aws-amplify/api";
import styles from "../../../styles/chat.module.scss";
import { Link } from "react-router-dom";

type WorkspaceOption = SelectProps.Option & { workspace_id?: string };
type ChatMessage = {
  role: "user" | "assistant";
  text: string;
  created_at?: string;
};

export default function Playground() {
  const [question, setQuestion] = useState("");
  const [topK] = useState("4");
  const [rerank] = useState(true);
  const [workspaces, setWorkspaces] = useState<WorkspaceOption[]>([]);
  const [workspace, setWorkspace] = useState<WorkspaceOption | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [lastContext, setLastContext] = useState<ChatChunk[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const subscriptionRef = useRef<any>(null);
  const seenMessages = useRef<Set<string>>(new Set());

  const topKNumber = useMemo(() => {
    const parsed = parseInt(topK, 10);
    return Number.isNaN(parsed) ? 4 : Math.max(1, parsed);
  }, [topK]);

  useEffect(() => {
    const load = async () => {
      try {
        const resp = (await API.graphql(
          graphqlOperation(LIST_WORKSPACES)
        )) as { data?: { listWorkspaces: Workspace[] } };
        const options =
          resp.data?.listWorkspaces?.map(
            (ws): WorkspaceOption => ({
              value: ws.workspace_id ?? "",
              label: ws.name ?? ws.workspace_id ?? "Workspace",
              workspace_id: ws.workspace_id ?? undefined,
              description: ws.metric ?? ws.language ?? undefined,
            })
          ) ?? [];
        setWorkspaces(options);
      } catch (err) {
        console.error("Failed to load workspaces", err);
      }
    };
    load();
  }, []);

  useEffect(() => {
    if (!sessionId) return;
    if (subscriptionRef.current) {
      subscriptionRef.current.unsubscribe?.();
      subscriptionRef.current = null;
    }
    const sub = (API.graphql<GraphQLSubscription<any>>({
      query: RECEIVE_MESSAGES,
      variables: { session_id: sessionId },
      authMode: "AMAZON_COGNITO_USER_POOLS",
    }) as any)?.subscribe({
      next: ({ value }: any) => {
        const data = value?.data?.receiveMessages;
        if (!data) return;
        const key = `${data.session_id}-${data.role}-${data.created_at}-${data.content}`;
        if (seenMessages.current.has(key)) return;
        seenMessages.current.add(key);
        const incoming: ChatMessage = {
          role: data.role === "assistant" ? "assistant" : "user",
          text: data.content ?? "",
          created_at: data.created_at,
        };
        setMessages((prev) => [...prev, incoming]);
      },
      error: (err: unknown) => console.error("Subscription error", err),
    });
    subscriptionRef.current = sub;
    return () => {
      sub.unsubscribe?.();
      subscriptionRef.current = null;
    };
  }, [sessionId]);

  const handleSend = async () => {
    if (!question.trim()) return;
    setError(null);
    const currentQuestion = question;
    setQuestion("");
    setLoading(true);
    let currentSessionId = sessionId;
    try {
      if (!currentSessionId) {
        const created = (await API.graphql(
          graphqlOperation(CREATE_SESSION, {
            input: { name: "Playground session" },
          })
        )) as { data?: { createSession?: { session_id?: string } } };
        currentSessionId = created.data?.createSession?.session_id ?? null;
        if (currentSessionId) {
          setSessionId(currentSessionId);
        }
      }
      if (currentSessionId) {
        const createdAt = new Date().toISOString();
        const key = `${currentSessionId}-user-${createdAt}-${currentQuestion}`;
        seenMessages.current.add(key);
        setMessages((prev) => [
          ...prev,
          { role: "user", text: currentQuestion, created_at: createdAt },
        ]);
        await API.graphql(
          graphqlOperation(PUBLISH_MESSAGE, {
            input: {
              session_id: currentSessionId,
              role: "user",
              content: currentQuestion,
              created_at: createdAt,
              done: true,
            },
          })
        );
      }
    } catch (err) {
      console.error("Failed to create session/publish message", err);
    }
    try {
      const variables = {
        input: {
          question: currentQuestion,
          workspace_id: workspace?.workspace_id || null,
          rerank,
          topK: topKNumber,
        },
      };
      const resp = (await API.graphql(
        graphqlOperation(CHAT, variables)
      )) as { data?: { chat?: ChatResponse } };
      const chat = resp.data?.chat;
      const assistantText = chat?.answer ?? "Sin respuesta";
      if (currentSessionId) {
        const createdAt = new Date().toISOString();
        const key = `${currentSessionId}-assistant-${createdAt}-${assistantText}`;
        seenMessages.current.add(key);
        await API.graphql(
          graphqlOperation(PUBLISH_MESSAGE, {
            input: {
              session_id: currentSessionId,
              role: "assistant",
              content: assistantText,
              created_at: createdAt,
              done: true,
            },
          })
        );
      } else {
        setMessages((prev) => [
          ...prev,
          { role: "assistant", text: assistantText },
        ]);
      }
      setLastContext(chat?.context ?? []);
    } catch (err: any) {
      console.error("Chat failed", err);
      const detail = err?.errors?.[0]?.message || "No se pudo obtener respuesta";
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <BaseAppLayout
      info={
        <HelpPanel header={<Header variant="h3">Using the chat</Header>}>
          <p>
            This chat playground allows user to interact with a chosen LLM and
            optional RAG retriever. You can create new RAG workspaces via the{" "}
            <Link to="/rag/workspaces">Workspaces</Link> console.
          </p>
          <h3>Settings</h3>
          <p>
            Configure Top K and rerank to adjust retrieval. Data uploads and
            model selection are disabled in this environment.
          </p>
          <h3>Session history</h3>
          <p>
            A new session is created on your first message. Messages stream in
            via the subscription.
          </p>
        </HelpPanel>
      }
      toolsWidth={320}
      content={
        <ContentLayout
          header={<Header variant="h2">Playground</Header>}
          data-locator="chatbot-ai-container"
        >
          <div className={styles.chat_wrapper}>
            {error && (
              <Alert type="error" header="Error">
                {error}
              </Alert>
            )}

            <Select
              selectedOption={workspace}
              onChange={({ detail }) => setWorkspace(detail.selectedOption)}
              options={workspaces}
              placeholder="Seleccione un workspace o deje vacío"
            />

            <div className={styles.chat_messages}>
              {messages.length === 0 ? (
                <Box color="text-body-secondary">
                  Escribe tu pregunta para comenzar.
                </Box>
              ) : (
                messages.map((m, idx) => (
                  <div
                    key={`${m.role}-${idx}-${m.created_at ?? ""}`}
                    className={`${styles.message_line} ${
                      m.role === "user"
                        ? styles.message_user_line
                        : styles.message_ai_line
                    }`}
                  >
                    <div
                      className={`${styles.message_bubble} ${
                        m.role === "user" ? styles.message_user : ""
                      }`}
                    >
                      <strong>{m.role === "user" ? "Tú" : "Asistente"}:</strong>{" "}
                      {m.text}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className={styles.input_container}>
              <FormField
                label="Pregunta"
                errorText={error ?? undefined}
                constraintText="Escribe tu pregunta y presiona Enviar."
              >
                <Textarea
                  value={question}
                  onChange={({ detail }) => setQuestion(detail.value)}
                  placeholder="Escribe tu pregunta"
                  rows={2}
                />
              </FormField>
              <Box padding={{ top: "s" }}>
                <Button
                  variant="primary"
                  onClick={handleSend}
                  loading={loading}
                  disabled={!question.trim()}
                >
                  Enviar
                </Button>
                {loading && (
                  <Box padding={{ top: "xs" }}>
                    <Spinner size="large" />
                  </Box>
                )}
              </Box>
            </div>

            {lastContext.length > 0 && (
              <Container header={<Header variant="h3">Contexto usado</Header>}>
                <SpaceBetween size="s">
                  {lastContext.map((chunk, idx) => (
                    <Container
                      key={`${chunk.document_id}-${idx}`}
                      header={
                        <Header
                          variant="h3"
                          description={`Doc: ${chunk.document_id ?? "?"} | Score: ${
                            chunk.score ?? "-"
                          }`}
                        >
                          Chunk {chunk.chunk_id ?? idx + 1}
                        </Header>
                      }
                    >
                      <Box>{chunk.content}</Box>
                    </Container>
                  ))}
                </SpaceBetween>
              </Container>
            )}
          </div>
        </ContentLayout>
      }
    />
  );
}
