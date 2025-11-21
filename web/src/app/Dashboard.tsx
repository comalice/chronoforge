import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchRepos, fetchBenchmarks } from '../lib/api'

export default function Dashboard() {
  const { data: reposData, isLoading: reposLoading } = useQuery({
    queryKey: ['repos'],
    queryFn: () => fetchRepos(1, 5),
  })

  const { data: benchmarksData, isLoading: benchmarksLoading } = useQuery({
    queryKey: ['benchmarks'],
    queryFn: () => fetchBenchmarks({ page: 1, page_size: 5 }),
  })

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
        <p className="mt-2 text-gray-600">
          ChronoForge - Time-travel-capable knowledge lake for AI coding agents
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <StatCard
          title="Repositories"
          value={reposData?.total ?? '-'}
          loading={reposLoading}
          href="/repos"
        />
        <StatCard
          title="Benchmarks"
          value={benchmarksData?.total ?? '-'}
          loading={benchmarksLoading}
          href="/benchmarks"
        />
        <StatCard
          title="Active Jobs"
          value="-"
          loading={false}
          href="/jobs"
        />
      </div>

      {/* Recent Repos */}
      <div className="rounded-lg bg-white p-6 shadow">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Repositories</h2>
          <Link to="/repos" className="text-sm text-chrono-600 hover:text-chrono-700">
            View all
          </Link>
        </div>
        <div className="mt-4">
          {reposLoading ? (
            <p className="text-gray-500">Loading...</p>
          ) : reposData?.repos?.length > 0 ? (
            <ul className="divide-y divide-gray-200">
              {reposData.repos.map((repo: any) => (
                <li key={repo.id} className="py-3">
                  <Link
                    to={`/repos/${repo.id}`}
                    className="flex items-center justify-between hover:bg-gray-50 -mx-2 px-2 py-1 rounded"
                  >
                    <div>
                      <span className="font-medium text-gray-900">
                        {repo.owner}/{repo.name}
                      </span>
                      <span className="ml-2 text-sm text-gray-500">
                        {repo.default_branch}
                      </span>
                    </div>
                    <span className="text-sm text-gray-400">
                      {new Date(repo.created_at).toLocaleDateString()}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-gray-500">No repositories yet. Add one to get started!</p>
          )}
        </div>
      </div>

      {/* Recent Benchmarks */}
      <div className="rounded-lg bg-white p-6 shadow">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Benchmarks</h2>
          <Link to="/benchmarks" className="text-sm text-chrono-600 hover:text-chrono-700">
            View all
          </Link>
        </div>
        <div className="mt-4">
          {benchmarksLoading ? (
            <p className="text-gray-500">Loading...</p>
          ) : benchmarksData?.benchmarks?.length > 0 ? (
            <ul className="divide-y divide-gray-200">
              {benchmarksData.benchmarks.map((benchmark: any) => (
                <li key={benchmark.id} className="py-3">
                  <Link
                    to={`/benchmarks/${benchmark.id}`}
                    className="flex items-center justify-between hover:bg-gray-50 -mx-2 px-2 py-1 rounded"
                  >
                    <div>
                      <span className="font-mono text-sm">
                        {benchmark.fix_commit.substring(0, 8)}
                      </span>
                      <span className="ml-2 text-gray-600 truncate max-w-md inline-block">
                        {benchmark.commit_message?.substring(0, 60)}...
                      </span>
                    </div>
                    <StatusBadge status={benchmark.status} />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-gray-500">No benchmarks yet. Extract them from a repository!</p>
          )}
        </div>
      </div>
    </div>
  )
}

function StatCard({
  title,
  value,
  loading,
  href
}: {
  title: string
  value: string | number
  loading: boolean
  href: string
}) {
  return (
    <Link
      to={href}
      className="rounded-lg bg-white p-6 shadow transition-shadow hover:shadow-md"
    >
      <dt className="text-sm font-medium text-gray-500">{title}</dt>
      <dd className="mt-1 text-3xl font-semibold text-gray-900">
        {loading ? '...' : value}
      </dd>
    </Link>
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
