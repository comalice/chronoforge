import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import { fetchBenchmark, startEvaluation } from '../lib/api'

export default function BenchmarkDetail() {
  const { id } = useParams<{ id: string }>()
  const [agentVersion, setAgentVersion] = useState('claude-3-opus')

  const { data: benchmark, isLoading } = useQuery({
    queryKey: ['benchmark', id],
    queryFn: () => fetchBenchmark(id!),
    enabled: !!id,
  })

  const evalMutation = useMutation({
    mutationFn: () => startEvaluation(id!, agentVersion),
  })

  if (isLoading) {
    return <div className="text-center text-gray-500">Loading benchmark...</div>
  }

  if (!benchmark) {
    return <div className="text-center text-red-600">Benchmark not found</div>
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <Link to="/benchmarks" className="text-sm text-chrono-600 hover:text-chrono-700">
          &larr; Back to Benchmarks
        </Link>
        <h1 className="mt-2 text-2xl font-bold text-gray-900">
          Benchmark: {benchmark.fix_commit.substring(0, 8)}
        </h1>
        <p className="mt-1 text-gray-600">{benchmark.commit_message}</p>
      </div>

      {/* Info Grid */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <InfoCard title="Fix Commit" value={benchmark.fix_commit.substring(0, 12)} mono />
        <InfoCard title="Pre-fix Commit" value={benchmark.pre_fix_commit.substring(0, 12)} mono />
        <InfoCard
          title="Merged At"
          value={new Date(benchmark.merged_at).toLocaleDateString()}
        />
        <InfoCard title="Status" value={benchmark.status} />
      </div>

      {/* Details */}
      <div className="rounded-lg bg-white p-6 shadow">
        <h2 className="text-lg font-semibold">Details</h2>
        <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
          {benchmark.issue_url && (
            <div>
              <dt className="text-sm font-medium text-gray-500">Issue</dt>
              <dd>
                <a
                  href={benchmark.issue_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-chrono-600 hover:text-chrono-700"
                >
                  #{benchmark.issue_number}
                </a>
              </dd>
            </div>
          )}
          {benchmark.test_command && (
            <div>
              <dt className="text-sm font-medium text-gray-500">Test Command</dt>
              <dd className="font-mono text-sm">{benchmark.test_command}</dd>
            </div>
          )}
          {benchmark.test_files_changed?.length > 0 && (
            <div className="sm:col-span-2">
              <dt className="text-sm font-medium text-gray-500">Test Files Changed</dt>
              <dd className="mt-1">
                <ul className="list-inside list-disc text-sm">
                  {benchmark.test_files_changed.map((f: string) => (
                    <li key={f} className="font-mono">{f}</li>
                  ))}
                </ul>
              </dd>
            </div>
          )}
          {benchmark.src_files_changed?.length > 0 && (
            <div className="sm:col-span-2">
              <dt className="text-sm font-medium text-gray-500">Source Files Changed</dt>
              <dd className="mt-1">
                <ul className="list-inside list-disc text-sm">
                  {benchmark.src_files_changed.map((f: string) => (
                    <li key={f} className="font-mono">{f}</li>
                  ))}
                </ul>
              </dd>
            </div>
          )}
        </dl>
      </div>

      {/* Run Evaluation */}
      <div className="rounded-lg bg-white p-6 shadow">
        <h2 className="text-lg font-semibold">Run Evaluation</h2>
        <p className="mt-1 text-sm text-gray-500">
          Test an AI agent on this benchmark with time-travel constraints.
        </p>
        <div className="mt-4 flex items-end space-x-4">
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700">
              Agent Version
            </label>
            <select
              value={agentVersion}
              onChange={(e) => setAgentVersion(e.target.value)}
              className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-chrono-500 focus:outline-none focus:ring-1 focus:ring-chrono-500"
            >
              <option value="claude-3-opus">Claude 3 Opus</option>
              <option value="claude-3-sonnet">Claude 3 Sonnet</option>
              <option value="gpt-4">GPT-4</option>
              <option value="gpt-4-turbo">GPT-4 Turbo</option>
              <option value="custom">Custom Agent</option>
            </select>
          </div>
          <button
            onClick={() => evalMutation.mutate()}
            disabled={evalMutation.isPending || benchmark.status !== 'active'}
            className="rounded-md bg-chrono-600 px-6 py-2 text-sm font-medium text-white hover:bg-chrono-700 disabled:opacity-50"
          >
            {evalMutation.isPending ? 'Starting...' : 'Start Evaluation'}
          </button>
        </div>
        {evalMutation.data && (
          <div className="mt-4 rounded-md bg-green-50 p-4 text-sm text-green-700">
            Evaluation started! Workflow ID: {evalMutation.data.workflow_id}
          </div>
        )}
        {evalMutation.error && (
          <div className="mt-4 rounded-md bg-red-50 p-4 text-sm text-red-700">
            Failed to start evaluation
          </div>
        )}
      </div>
    </div>
  )
}

function InfoCard({
  title,
  value,
  mono = false
}: {
  title: string
  value: string
  mono?: boolean
}) {
  return (
    <div className="rounded-lg bg-white p-6 shadow">
      <dt className="text-sm font-medium text-gray-500">{title}</dt>
      <dd className={`mt-2 text-lg font-semibold ${mono ? 'font-mono' : ''}`}>
        {value}
      </dd>
    </div>
  )
}
