import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { SingleScreen } from './pages/SingleScreen'
import { MapPage } from './pages/MapPage'
import { AssetsPage, MarketplacePage, NgoPage, ProvenancePage } from './pages/S8Pages'

/**
 * The application shell.
 *
 * Six views, one navigation. The ordering follows the chain rather than the
 * feature list: measure and verify first, then what follows from an unresolved
 * reconciliation, and provenance last because it is what makes every other view
 * checkable. The map sits second because it answers "where is any of this?" before
 * the numbers are worth reading.
 *
 * There is deliberately no login, no settings page and no admin route. The API is
 * read-only and there is nothing here to configure: every number comes from an
 * artifact on disk, and the way to change one is to edit the Python stage and
 * re-run it.
 */
export default function App() {
  return (
    <BrowserRouter>
      <div className="shell">
        <header className="topbar">
          <div className="topbar-inner">
            <div className="brand">
              EcoBrain <span>813 PoC · Al Qusais</span>
            </div>
            <nav className="nav">
              <NavLink to="/chain">Chain</NavLink>
              <NavLink to="/map">Map</NavLink>
              <NavLink to="/marketplace">Marketplace</NavLink>
              <NavLink to="/ngo">NGO</NavLink>
              <NavLink to="/assets">Assets</NavLink>
              <NavLink to="/provenance">Provenance</NavLink>
            </nav>
          </div>
        </header>

        <main className="main">
          <Routes>
            <Route path="/" element={<Navigate to="/chain" replace />} />
            <Route path="/chain" element={<SingleScreen />} />
            <Route path="/map" element={<MapPage />} />
            <Route path="/marketplace" element={<MarketplacePage />} />
            <Route path="/ngo" element={<NgoPage />} />
            <Route path="/assets" element={<AssetsPage />} />
            <Route path="/provenance" element={<ProvenancePage />} />
            <Route path="*" element={<Navigate to="/chain" replace />} />
          </Routes>
        </main>

        <footer className="footer">
          A proof of concept. No carbon credit, no certification, no price, no trade.
          Emissions are gross and reconciliation is unresolved —{' '}
          <span className="mono">this screen shows what the evidence supports, not what it would be convenient to show.</span>
        </footer>
      </div>
    </BrowserRouter>
  )
}
