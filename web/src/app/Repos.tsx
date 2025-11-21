import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchRepos, createRepo, deleteRepo } from '../lib/api'

export default function Repos() {
  const [newRepoUrl, setNewRepoUrl] = useState('')
  const [showAddForm, setShowAddForm] = useState(false)
  const queryClient = useQueryClient()

  const { data, isLoading, error } = useQuery({
    queryKey: ['repos'],
    queryFn: () => fetchRepos(1, 50),
  })

  const createMutation = useMutation({
    mutationFn: createRepo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['repos'] })
      setNewRepoUrl('')
      setShowAddForm(false)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: deleteRepo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['repos'] })
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (newRepoUrl.trim()) {
      createMutation.mutate(newRepoUrl.trim())
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Repositories</h1>
          <p className="mt-1 text-gray-600">
            Manage your tracked GitHub repositories
          </p>
        </div>
        <button
          onClick={() => setShowAddForm(!showAddForm)}
          className="rounded-md bg-chrono-600 px-4 py-2 text-sm font-medium text-white hover:bg-chrono-700"
        >
          Add Repository
        </button>
      </div>

      {/* Add Form */}
      {showAddForm && (
        <form onSubmit={handleSubmit} className="rounded-lg bg-white p-6 shadow">
          <label className="block text-sm font-medium text-gray-700">
            GitHub Repository URL
          </label>
          <div className="mt-2 flex space-x-3">
            <input
              type="url"
              value={newRepoUrl}
              onChange={(e) => setNewRepoUrl(e.target.value)}
              placeholder="https://github.com/owner/repo"
              className="block w-full rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-chrono-500 focus:outline-none focus:ring-1 focus:ring-chrono-500"
              required
            />
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="rounded-md bg-chrono-600 px-4 py-2 text-sm font-medium text-white hover:bg-chrono-700 disabled:opacity-50"
            >
              {createMutation.isPending ? 'Adding...' : 'Add'}
            </button>
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
          {createMutation.error && (
            <p className="mt-2 text-sm text-red-600">
              {(createMutation.error as any).response?.data?.detail || 'Failed to add repository'}
            </p>
          )}
        </form>
      )}

      {/* Repository List */}
      <div className="rounded-lg bg-white shadow">
        {isLoading ? (
          <div className="p-6 text-center text-gray-500">Loading repositories...</div>
        ) : error ? (
          <div className="p-6 text-center text-red-600">Failed to load repositories</div>
        ) : data?.repos?.length > 0 ? (
          <ul className="divide-y divide-gray-200">
            {data.repos.map((repo: any) => (
              <li key={repo.id} className="p-6 hover:bg-gray-50">
                <div className="flex items-center justify-between">
                  <div className="flex-1">
                    <Link
                      to={`/repos/${repo.id}`}
                      className="text-lg font-medium text-chrono-600 hover:text-chrono-700"
                    >
                      {repo.owner}/{repo.name}
                    </Link>
                    <div className="mt-1 flex items-center space-x-4 text-sm text-gray-500">
                      <span>Branch: {repo.default_branch}</span>
                      {repo.last_ingested_commit && (
                        <span>Last commit: {repo.last_ingested_commit.substring(0, 7)}</span>
                      )}
                      <span>Added: {new Date(repo.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <Link
                      to={`/repos/${repo.id}`}
                      className="rounded-md border border-gray-300 px-3 py-1 text-sm text-gray-700 hover:bg-gray-50"
                    >
                      View
                    </Link>
                    <button
                      onClick={() => {
                        if (confirm('Are you sure you want to delete this repository?')) {
                          deleteMutation.mutate(repo.id)
                        }
                      }}
                      className="rounded-md border border-red-300 px-3 py-1 text-sm text-red-700 hover:bg-red-50"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="p-6 text-center text-gray-500">
            No repositories yet. Add one to get started!
          </div>
        )}
      </div>
    </div>
  )
}
