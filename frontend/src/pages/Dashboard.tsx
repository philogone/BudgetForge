import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, fmt, fmtPct, num } from "../api";
import { useApp } from "../context";
import type { Dashboard as Dash, Node } from "../types";
import { ErrorBox, Gauge, Spinner } from "../ui";

const COLORS = ["#1e3a5f", "#2c5d95", "#4f8bc9", "#7fb069", "#e6aa68", "#ca3c25", "#8d6a9f"];
const MONTHS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"];

function Kpi({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: "red" }) {
  return (
    <div className="card">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-xl font-bold ${tone === "red" ? "text-red-600" : "text-brand-600"}`}>{value}</div>
      {sub && <div className="text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

function Row({ n, basis, depth, open, toggle }: { n: Node; basis: "ht" | "ttc"; depth: number; open?: boolean; toggle?: () => void }) {
  const rate = num(n.consumption_rate[basis]);
  const over = num(n.engaged[basis]) > num(n.allocated);
  return (
    <tr className={depth === 0 ? "bg-slate-50 font-semibold" : ""}>
      <td className="td">
        <span style={{ paddingLeft: depth * 20 }} className="inline-flex items-center gap-2">
          {toggle ? <button onClick={toggle} className="w-4 text-slate-500" aria-label={open ? "Replier" : "Déplier"}>{open ? "▾" : "▸"}</button> : <span className="w-4" />}
          {n.name}{!n.active && <em className="text-xs font-normal text-slate-400">(désactivé)</em>}
        </span>
      </td>
      <td className="td text-right">{fmt(n.allocated)}</td>
      <td className="td text-right">{fmt(n.engaged[basis])}</td>
      <td className="td text-right">{fmt(n.invoiced[basis])}</td>
      <td className={`td text-right ${over ? "font-semibold text-red-600" : ""}`}>{fmt(n.remaining_to_commit[basis])}</td>
      <td className="td w-40"><div className="flex items-center gap-2"><Gauge value={rate} over={over} /><span className="w-14 text-right text-xs">{fmtPct(rate)}</span></div></td>
    </tr>
  );
}

export default function Dashboard() {
  const { year, basis, setBasis } = useApp();
  const [d, setD] = useState<Dash | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [open, setOpen] = useState<Record<number, boolean>>({});

  useEffect(() => {
    setD(null); setErr(null);
    api<Dash>(`/dashboard/${year}?basis=${basis}`).then(setD).catch((e) => setErr(e.message));
  }, [year, basis]);

  if (err) return <ErrorBox msg={err} />;
  if (!d) return <Spinner />;
  const k = d.kpis;
  const pie = d.categories.map((c) => ({ name: c.name, value: num(c.allocated) })).filter((p) => p.value > 0);
  const bars = d.categories.map((c) => ({ name: c.name, Alloué: num(c.allocated), Engagé: num(c.engaged[basis]), Facturé: num(c.invoiced[basis]) }));
  const monthly = d.monthly.map((m) => ({ mois: MONTHS[m.month - 1], Engagé: num(m.engaged), Facturé: num(m.invoiced) }));
  const alerts = d.overruns.length + d.missing_proofs.length;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold">Dashboard {d.year}</h1>
        <div className="inline-flex overflow-hidden rounded-md border border-slate-300" role="group" aria-label="Base de calcul">
          {(["ht", "ttc"] as const).map((b) => (
            <button key={b} onClick={() => setBasis(b)} aria-pressed={basis === b}
              className={`px-4 py-1.5 text-sm font-medium ${basis === b ? "bg-brand-600 text-white" : "bg-white text-slate-700 hover:bg-slate-100"}`}>{b.toUpperCase()}</button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Kpi label="Budget alloué" value={fmt(k.allocated)} />
        <Kpi label="Budget engagé" value={fmt(k.engaged)} />
        <Kpi label="Budget facturé" value={fmt(k.invoiced)} sub="consommé" />
        <Kpi label="Reste à engager" value={fmt(k.remaining_to_commit)} tone={num(k.remaining_to_commit) < 0 ? "red" : undefined} />
        <Kpi label="Reste à payer" value={fmt(k.remaining_to_pay)} />
        <Kpi label="Taux de consommation" value={fmtPct(k.consumption_rate)} />
      </div>
      <div className="card flex flex-wrap gap-x-8 gap-y-1 text-sm">
        <span className="font-semibold">Récapitulatif TVA</span>
        <span>TVA sur engagé : <b>{fmt(k.total_vat_engaged)}</b></span>
        <span>TVA sur facturé : <b>{fmt(k.total_vat_invoiced)}</b></span>
        <span className="text-slate-500">Affichage en {basis.toUpperCase()} · les enveloppes sont comparées au montant {basis.toUpperCase()}.</span>
      </div>

      {alerts > 0 && (
        <div className="card border-amber-300 bg-amber-50" role="region" aria-label="Alertes">
          <h2 className="mb-2 font-semibold text-amber-900">⚠ Alertes ({alerts})</h2>
          <ul className="space-y-1 text-sm text-amber-900">
            {d.overruns.map((o, i) => <li key={`o${i}`}>Dépassement : <b>{o.category} › {o.subcategory}</b> — engagé {fmt(o.engaged)} pour {fmt(o.allocated)} alloués (+{fmt(o.overrun)})</li>)}
            {d.missing_proofs.map((m) => <li key={`m${m.expense_id}`}>Facturé sans justificatif PDF : <b>{m.label}</b> ({m.supplier || "fournisseur n.c."}{m.invoice_number ? `, ${m.invoice_number}` : ""}) — {fmt(m.amount)}</li>)}
          </ul>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card">
          <h2 className="mb-2 font-semibold">Répartition du budget par catégorie</h2>
          {pie.length === 0 ? <p className="text-sm text-slate-500">Aucune enveloppe saisie.</p> : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={pie} dataKey="value" nameKey="name" outerRadius={95} label={(p) => p.name}>
                  {pie.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip formatter={(v: number) => fmt(v)} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
        <div className="card">
          <h2 className="mb-2 font-semibold">Alloué / engagé / facturé par catégorie</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={bars}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" fontSize={11} /><YAxis fontSize={11} tickFormatter={(v) => `${v / 1000}k`} />
              <Tooltip formatter={(v: number) => fmt(v)} /><Legend />
              <Bar dataKey="Alloué" fill="#9db7d5" /><Bar dataKey="Engagé" fill="#2c5d95" /><Bar dataKey="Facturé" fill="#1e3a5f" /></BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card">
        <h2 className="mb-2 font-semibold">Évolution mensuelle — engagé vs facturé ({basis.toUpperCase()})</h2>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={monthly}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="mois" fontSize={11} /><YAxis fontSize={11} tickFormatter={(v) => `${v / 1000}k`} />
            <Tooltip formatter={(v: number) => fmt(v)} /><Legend /><Bar dataKey="Engagé" fill="#4f8bc9" /><Bar dataKey="Facturé" fill="#1e3a5f" /></BarChart>
        </ResponsiveContainer>
      </div>

      <div className="card overflow-x-auto p-0">
        <table className="w-full">
          <thead className="border-b border-slate-200"><tr>
            <th className="th">Catégorie / pôle</th><th className="th text-right">Alloué</th><th className="th text-right">Engagé</th>
            <th className="th text-right">Facturé</th><th className="th text-right">Reste à engager</th><th className="th">Consommation</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {d.categories.map((c) => (
              <FragmentRows key={c.id} c={c} basis={basis} open={!!open[c.id!]} toggle={() => setOpen((o) => ({ ...o, [c.id!]: !o[c.id!] }))} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function FragmentRows({ c, basis, open, toggle }: { c: Node; basis: "ht" | "ttc"; open: boolean; toggle: () => void }) {
  return (
    <>
      <Row n={c} basis={basis} depth={0} open={open} toggle={toggle} />
      {open && c.children.map((s) => <Row key={s.id} n={s} basis={basis} depth={1} />)}
    </>
  );
}
