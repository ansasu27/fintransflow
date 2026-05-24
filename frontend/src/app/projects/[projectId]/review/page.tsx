import { ReviewProjectClient } from "./ReviewProjectClient";

export default function ProjectReviewPage({ params }: { params: { projectId: string } }) {
  return <ReviewProjectClient projectId={params.projectId} />;
}
