import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import { fetchRepo, fetchBenchmarks, startIngestion, extractBenchmarks } from '../lib/api'

export default function RepoDetail() {
  const { id } = useParams<{ id: string }>()

  const { data: repo, isLoading: repoLoading } = useQuery({
    queryKey: ['repo', id],
    queryFn: () => fetchRepo(id!),
    enabled: !!id,
  })

  const { data: benchmarksData, isLoading: benchmarksLoading } = useQuery({
    queryKey: ['benchmarks', { repo_id: id }],
    queryFn: () => fetchBenchmarks({ repo_id: id, page_size: 20 }),
    enabled: !!id,
  })

  const ingestionMutation = useMutation({
    mutationFn: () => startIngestion(id!, true),
  })

  const extractMutation = useMutation({
    mutationFn: () => extractBenchmarks(id!),
  })

  if (repoLoading) {
    return <div className="text-center text-gray-500">Loading repository...</div>
  }

  if (!repo) {
    return <div className="text-center text-red-600">Repository not found</div>
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <Link to="/repos" className="text-sm text-chrono-600 hover:text-chrono-700">
            &larr; Back to Repositories
          </Link>
          <h1 className="mt-2 text-2xl font-bold text-gray-900">
            {repo.owner}/{repo.name}
          </h1>
          <a
            href={repo.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-gray-500 hover:text-gray-700"
          >
            {repo.url}
          </a>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={() => ingestionMutation.mutate()}
            disabled={ingestionMutation.isPending}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            {ingestionMutation.isPending ? 'Running...' : 'Run Ingestion'}
          </button>
          <button
            onClick={() => extractMutation.mutate()}
            disabled={extractMutation.isPending}
            className="rounded-md bg-chrono-600 px-4 py-2 text-sm font-medium text-white hover:bg-chrono-700 disabled:opacity-50"
          >
            {extractMutation.isPending ? 'Extracting...' : 'Extract Benchmarks'}
          </button>
        </div>
      </div>

      {/* Mutation Results */}
      {ingestionMutation.data && (
        <div className="rounded-md bg-green-50 p-4 text-sm text-green-700">
          Ingestion started! Workflow ID: {ingestionMutation.data.workflow_id}
        </div>
      )}
      {extractMutation.data && (
        <div className="rounded-md bg-green-50 p-4 text-sm text-green-700">
          Benchmark extraction started! Workflow ID: {extractMutation.data.workflow_id}
        </div>
      )}

      {/* Info Cards */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
        <div className="rounded-lg bg-white p-6 shadow">
          <h3 className="text-sm font-medium text-gray-500">Default Branch</h3>
          <p className="mt-2 text-lg font-semibold">{repo.default_branch}</p>
        </div>
        <div className="rounded-lg bg-white p-6 shadow">
          <h3 className="text-sm font-medium text-gray-500">Last Ingested</h3>
          <p className="mt-2 text-lg font-semibold font-mono">
            {repo.last_ingested_commit?.substring(0, 7) || 'Never'}
          </p>
        </div>
        <div className="rounded-lg bg-white p-6 shadow">
          <h3 className="text-sm font-medium text-gray-500">Benchmarks</h3>
          <p className="mt-2 text-lg font-semibold">
            {benchmarksLoading ? '...' : benchmarksData?.total ?? 0}
          </p>
        </div>
      </div>

      {/* Benchmarks List */}
      <div className="rounded-lg bg-white shadow">
        <div className="border-b px-6 py-4">
          <h2 className="text-lg font-semibold">Benchmarks</h2>
        </div>
        {benchmarksLoading ? (
          <div className="p-6 text-center text-gray-500">Loading benchmarks...</div>
        ) : benchmarksData?.benchmarks?.length > 0 ? (
          <ul className="divide-y divide-gray-200">
            {benchmarksData.benchmarks.map((benchmark: any) => (
              <li key={benchmark.id} className="px-6 py-4 hover:bg-gray-50">
                <Link to={`/benchmarks/${benchmark.id}`} className="block">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-mono text-sm">
                        {benchmark.fix_commit.substring(0, 8)}
                      </span>
                      <span className="ml-2 text-gray-600">
                        {benchmark.commit_message?.substring(0, 80)}
                      </span>
                    </div>
                    <div className="flex items-center space-x-3">
                      {benchmark.issue_number && (
                        <span className="text-sm text-gray-500">
                          #{benchmark.issue_number}
                        </span>
                      )}
                      <StatusBadge status={benchmark.status} />
                    </div>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <div className="p-6 text-center text-gray-500">
            No benchmarks found. Click "Extract Benchmarks" to discover them.
          </div>
        )}
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    active: 'bg-green-100 text-green-800',
    disabled: 'bg-gray-100 text-gray-800',
    invalid: 'bg-red-100 text-red-800',
  }

  return (
    <span className={`inline-flex rounded-full px-2 py-1 text-xs font-semibold ${colors[status] || colors.active}`}>
      {status}
    </span>
  )
}
