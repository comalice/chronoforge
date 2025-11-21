import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './app/Dashboard'
import Repos from './app/Repos'
import RepoDetail from './app/RepoDetail'
import Benchmarks from './app/Benchmarks'
import BenchmarkDetail from './app/BenchmarkDetail'
import Jobs from './app/Jobs'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="repos" element={<Repos />} />
        <Route path="repos/:id" element={<RepoDetail />} />
        <Route path="benchmarks" element={<Benchmarks />} />
        <Route path="benchmarks/:id" element={<BenchmarkDetail />} />
        <Route path="jobs" element={<Jobs />} />
      </Route>
    </Routes>
  )
}

export default App
