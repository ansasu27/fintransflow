import { ProjectFilesClient } from "./ProjectFilesClient";

export default function ProjectFilesPage({ params }: { params: { projectId: string } }) {
  return <ProjectFilesClient projectId={params.projectId} />;
}
