import { useContext } from "react";
import {
  BrowserRouter,
  HashRouter,
  Navigate,
  Route,
  Routes,
} from "react-router-dom";
import { AppContext } from "./common/app-context";
import { UserContext } from "./common/user-context";
import { UserRole } from "./common/types";
import Layout from "./layout";
import NotFound from "./pages/not-found";
import Playground from "./pages/chatbot/playground/playground";
import Workspaces from "./pages/rag/workspaces/workspaces";
import WorkspaceDetail from "./pages/rag/workspace/workspace";
import UnderConstruction from "./pages/under-construction";
import "./styles/app.scss";

function App() {
  const appContext = useContext(AppContext);
  const userContext = useContext(UserContext);
  const Router = appContext?.config.privateWebsite ? HashRouter : BrowserRouter;
  const isAdmin =
    userContext?.userRoles?.includes(UserRole.ADMIN) === true ||
    userContext?.userRoles?.includes(UserRole.WORKSPACE_MANAGER) === true;

  return (
    <div style={{ height: "100%" }}>
      <Router>
        <div>
          <Routes>
            <Route
              index
              path="/"
              element={<Navigate to="/chatbot/playground" replace />}
            />
            <Route
              path="/chatbot/playground"
              element={
                <Layout showHeader={true}>
                  <Playground />
                </Layout>
              }
            />
            <Route
              path="/chatbot/sessions"
              element={
                <Layout showHeader={true}>
                  <UnderConstruction />
                </Layout>
              }
            />
            <Route
              path="/chatbot/multichat"
              element={
                <Layout showHeader={true}>
                  <UnderConstruction />
                </Layout>
              }
            />
            <Route
              path="/chatbot/models"
              element={
                <Layout showHeader={true}>
                  <UnderConstruction />
                </Layout>
              }
            />
            {isAdmin && (
              <>
                <Route
                  path="/rag/dashboard"
                  element={
                    <Layout showHeader={true}>
                      <UnderConstruction />
                    </Layout>
                  }
                />
                <Route
                  path="/rag/engines"
                  element={
                    <Layout showHeader={true}>
                      <UnderConstruction />
                    </Layout>
                  }
                />
                <Route
                  path="/rag/embeddings"
                  element={
                    <Layout showHeader={true}>
                      <UnderConstruction />
                    </Layout>
                  }
                />
                <Route
                  path="/rag/cross-encoders"
                  element={
                    <Layout showHeader={true}>
                      <UnderConstruction />
                    </Layout>
                  }
                />
                <Route
                  path="/rag/semantic-search"
                  element={
                    <Layout showHeader={true}>
                      <UnderConstruction />
                    </Layout>
                  }
                />
              </>
            )}
            <Route
              path="/rag/workspaces"
              element={
                <Layout showHeader={true}>
                  <Workspaces />
                </Layout>
              }
            />
            <Route
              path="/rag/workspaces/:workspaceId"
              element={
                <Layout showHeader={true}>
                  <WorkspaceDetail />
                </Layout>
              }
            />
            {isAdmin && (
              <Route
                path="/admin/*"
                element={
                  <Layout showHeader={true}>
                    <UnderConstruction />
                  </Layout>
                }
              />
            )}
            <Route
              path="*"
              element={
                <Layout showHeader={true}>
                  <NotFound />
                </Layout>
              }
            />
          </Routes>
        </div>
      </Router>
    </div>
  );
}

export default App;
