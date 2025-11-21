import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchBenchmarks } from '../lib/api'

export default function Benchmarks() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['benchmarks'],
    queryFn: () => fetchBenchmarks({ page_size: 50 }),
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Benchmarks</h1>
        <p className="mt-1 text-gray-600">
          Historical bugs discovered for AI agent evaluation
        </p>
      </div>

      {/* Benchmarks List */}
      <div className="rounded-lg bg-white shadow">
        {isLoading ? (
          <div className="p-6 text-center text-gray-500">Loading benchmarks...</div>
        ) : error ? (
          <div className="p-6 text-center text-red-600">Failed to load benchmarks</div>
        ) : data?.benchmarks?.length > 0 ? (
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Commit
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Repository
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Message
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Merged
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Status
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Evals
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 bg-white">
              {data.benchmarks.map((benchmark: any) => (
                <tr key={benchmark.id} className="hover:bg-gray-50">
                  <td className="whitespace-nowrap px-6 py-4">
                    <Link
                      to={`/benchmarks/${benchmark.id}`}
                      className="font-mono text-sm text-chrono-600 hover:text-chrono-700"
                    >
                      {benchmark.fix_commit.substring(0, 8)}
                    </Link>
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-500">
                    {benchmark.owner}/{benchmark.repo_name}
                  </td>
                  <td className="max-w-xs truncate px-6 py-4 text-sm text-gray-900">
                    {benchmark.commit_message?.substring(0, 60)}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-500">
                    {new Date(benchmark.merged_at).toLocaleDateString()}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4">
                    <StatusBadge status={benchmark.status} />
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-500">
                    {benchmark.success_count ?? 0}/{benchmark.evaluation_count ?? 0}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div className="p-6 text-center text-gray-500">
            No benchmarks yet. Extract them from a repository to get started.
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
