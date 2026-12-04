import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useApp } from "./context";
import Admin from "./pages/Admin";
import Budget from "./pages/Budget";
import Dashboard from "./pages/Dashboard";
import Exports from "./pages/Exports";
import Expenses from "./pages/Expenses";
import Login from "./pages/Login";
import { Spinner } from "./ui";

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-1.5 text-sm font-medium ${isActive ? "bg-white/20 text-white" : "text-brand-100 hover:bg-white/10"}`;

export default function App() {
  const { user, ready, isAdmin, years, year, setYear, logout } = useApp();
  if (!ready) return <Spinner />;
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route path="*" element={!user ? <Navigate to="/login" replace /> : (
        <div className="min-h-screen">
          <header className="bg-brand-600 shadow">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-2">
              <span className="mr-4 text-lg font-bold text-white">BudgetForge</span>
              <nav className="flex flex-wrap gap-1" aria-label="Navigation principale">
                <NavLink to="/" end className={link}>Dashboard</NavLink>
                <NavLink to="/expenses" className={link}>Dépenses</NavLink>
                <NavLink to="/budget" className={link}>Budget</NavLink>
                <NavLink to="/exports" className={link}>Exports</NavLink>
                {isAdmin && <NavLink to="/admin" className={link}>Administration</NavLink>}
              </nav>
              <div className="ml-auto flex items-center gap-3 text-sm text-brand-100">
                <label className="flex items-center gap-2">Année
                  <select className="rounded border-0 bg-white px-2 py-1 text-slate-800" value={year ?? ""} onChange={(e) => setYear(Number(e.target.value))}>
                    {years.length === 0 && <option value="">—</option>}
                    {years.map((y) => <option key={y}>{y}</option>)}
                  </select>
                </label>
                <span className="hidden sm:inline">{user.full_name || user.email} · {isAdmin ? "Gestionnaire" : "Lecteur"}</span>
                <button className="rounded px-2 py-1 hover:bg-white/10" onClick={logout}>Déconnexion</button>
              </div>
            </div>
          </header>
          <main className="mx-auto max-w-7xl p-4">
            {year === null ? (
              <div className="space-y-4">
                <div className="card">
                  <p className="mb-1 font-medium">Aucune année budgétaire.</p>
                  <p className="text-sm text-slate-600">{isAdmin ? "Créez la première année ci-dessous." : "Demandez à un gestionnaire de créer une année."}</p>
                </div>
                {isAdmin && <Budget />}
              </div>
            ) : (
              <Routes>
                <Route index element={<Dashboard />} />
                <Route path="expenses" element={<Expenses />} />
                <Route path="budget" element={<Budget />} />
                <Route path="exports" element={<Exports />} />
                <Route path="admin" element={isAdmin ? <Admin /> : <Navigate to="/" replace />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            )}
          </main>
        </div>
      )} />
    </Routes>
  );
}
