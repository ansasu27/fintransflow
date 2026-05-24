import { ProjectDashboardClient } from "./ProjectDashboardClient";

export default function ProjectDashboardPage({ params }: { params: { projectId: string } }) {
  return <ProjectDashboardClient projectId={params.projectId} />;
}

