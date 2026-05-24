import { PipelineProjectClient } from "./PipelineProjectClient";

export default function ProjectPipelinePage({ params }: { params: { projectId: string } }) {
  return <PipelineProjectClient projectId={params.projectId} />;
}
