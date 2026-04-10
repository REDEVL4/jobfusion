import { JobDetailWorkspace } from "@/components/jobfusion/job-detail-workspace";

export default async function JobDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <JobDetailWorkspace jobId={id} />;
}

