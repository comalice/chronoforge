import { Outlet, Link, useLocation } from 'react-router-dom'
import { clsx } from 'clsx'

const navigation = [
  { name: 'Dashboard', href: '/' },
  { name: 'Repositories', href: '/repos' },
  { name: 'Benchmarks', href: '/benchmarks' },
  { name: 'Jobs', href: '/jobs' },
]

export default function Layout() {
  const location = useLocation()

  return (
    <div className="min-h-screen">
      {/* Header */}
      <header className="bg-chrono-900 text-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between">
            {/* Logo */}
            <div className="flex items-center">
              <Link to="/" className="flex items-center space-x-2">
                <span className="text-2xl font-bold">ChronoForge</span>
              </Link>
            </div>

            {/* Navigation */}
            <nav className="flex space-x-4">
              {navigation.map((item) => {
                const isActive =
                  item.href === '/'
                    ? location.pathname === '/'
                    : location.pathname.startsWith(item.href)

                return (
                  <Link
                    key={item.name}
                    to={item.href}
                    className={clsx(
                      'rounded-md px-3 py-2 text-sm font-medium transition-colors',
                      isActive
                        ? 'bg-chrono-700 text-white'
                        : 'text-chrono-100 hover:bg-chrono-800 hover:text-white'
                    )}
                  >
                    {item.name}
                  </Link>
                )
              })}
            </nav>
          </div>
        </div>
      </header>

      {/* Main content */}
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="border-t bg-white">
        <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
          <p className="text-center text-sm text-gray-500">
            ChronoForge - Time-Travel Knowledge Lake for AI Coding Agents
          </p>
        </div>
      </footer>
    </div>
  )
}
