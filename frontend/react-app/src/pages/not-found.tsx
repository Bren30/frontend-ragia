import { Alert, Box } from "@cloudscape-design/components";
import { CHATBOT_NAME } from "../common/constants";

export default function NotFound() {
  return (
    <Box
      padding="l"
      textAlign="center"
      variant="awsui-key-label"
      color="text-status-error"
    >
      <Alert header="404. Page Not Found" type="error">
        No encontramos la ruta solicitada en {CHATBOT_NAME}.
      </Alert>
    </Box>
  );
}
