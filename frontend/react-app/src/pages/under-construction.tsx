import { Alert, Box, Container, Header } from "@cloudscape-design/components";
import BaseAppLayout from "../components/base-app-layout";

export default function UnderConstruction() {
  return (
    <BaseAppLayout
      content={
        <Container header={<Header variant="h2">En construccion</Header>}>
          <Box>
            Esta seccion existe en el proyecto original, pero aun no esta
            habilitada en esta version. Proximamente se re-activara.
          </Box>
          <Alert statusIconAriaLabel="info" header="En construccion">
            La funcionalidad se mantiene deshabilitada por ahora.
          </Alert>
        </Container>
      }
    />
  );
}
