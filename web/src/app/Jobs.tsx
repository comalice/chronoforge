import { useQuery } from '@tanstack/react-query'
import { fetchJob } from '../lib/api'

export default function Jobs() {
  // For now, this is a placeholder. In a real implementation,
  // we'd list recent jobs from Temporal or a jobs table.

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Jobs</h1>
        <p className="mt-1 text-gray-600">
          Monitor running and completed workflow jobs
        </p>
      </div>

      {/* Jobs Table */}
      <div className="rounded-lg bg-white shadow">
        <div className="border-b px-6 py-4">
          <h2 className="text-lg font-semibold">Recent Jobs</h2>
        </div>
        <div className="p-6">
          <p className="text-gray-500">
            Job tracking will be available once you start running ingestion or evaluation workflows.
          </p>
          <p className="mt-4 text-sm text-gray-400">
            Tip: You can view Temporal workflows directly in the Temporal UI at{' '}
            <a
              href="http://localhost:8080"
              target="_blank"
              rel="noopener noreferrer"
              className="text-chrono-600 hover:text-chrono-700"
            >
              localhost:8080
            </a>
          </p>
        </div>
      </div>

      {/* Job Status Legend */}
      <div className="rounded-lg bg-white p-6 shadow">
        <h3 className="text-sm font-medium text-gray-900">Job Status Legend</h3>
        <div className="mt-4 flex flex-wrap gap-4">
          <StatusBadge status="PENDING" />
          <StatusBadge status="RUNNING" />
          <StatusBadge status="COMPLETED" />
          <StatusBadge status="FAILED" />
          <StatusBadge status="CANCELLED" />
        </div>
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    PENDING: 'bg-yellow-100 text-yellow-800',
    RUNNING: 'bg-blue-100 text-blue-800',
    COMPLETED: 'bg-green-100 text-green-800',
    FAILED: 'bg-red-100 text-red-800',
    CANCELLED: 'bg-gray-100 text-gray-800',
  }

  return (
    <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${colors[status] || colors.PENDING}`}>
      {status}
    </span>
  )
}
