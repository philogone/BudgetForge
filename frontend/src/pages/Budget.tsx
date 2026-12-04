import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, fmt } from "../api";
import { useApp } from "../context";
import type { Node } from "../types";
import { ErrorBox, Field, Modal, Spinner } from "../ui";

type Kind = "categories" | "subcategories";

export default function Budget() {
  const { year, years, isAdmin, refreshYears, setYear } = useApp();
  const [tree, setTree] = useState<Node | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [yearModal, setYearModal] = useState(false);

  const load = useCallback(async () => {
    if (year === null) { setTree(null); return; }
    try { setTree((await api<{ total: Node }>(`/budgets/${year}`)).total); setErr(null); } catch (e: any) { setErr(e.message); }
  }, [year]);
  useEffect(() => { load(); }, [load]);

  // exécute une action admin puis recharge ; les erreurs métier (409…) sont affichées
  async function run(fn: () => Promise<unknown>) {
    try { await fn(); setErr(null); await load(); } catch (e: any) { setErr(e.message); }
  }

  function addCategory() {
    const name = prompt("Nom de la nouvelle catégorie principale :");
    if (name?.trim()) run(() => api(`/years/${year}/categories`, "POST", { name }));
  }
  function addSub(catId: number) {
    const name = prompt("Nom du nouveau pôle / sous-catégorie :");
    if (name?.trim()) run(() => api(`/categories/${catId}/subcategories`, "POST", { name, allocated: "0.00" }));
  }
  function rename(kind: Kind, n: Node) {
    const name = prompt("Nouveau nom :", n.name);
    if (name?.trim() && name !== n.name) run(() => api(`/${kind}/${n.id}`, "PATCH", { name }));
  }
  function del(kind: Kind, n: Node) {
    if (confirm(`Supprimer « ${n.name} » ? (impossible si des dépenses y sont rattachées)`)) run(() => api(`/${kind}/${n.id}`, "DELETE"));
  }
  function setAlloc(n: Node, value: string) {
    if (value === "" || Number(value) < 0 || Number(value) === Number(n.allocated)) return;
    run(() => api(`/subcategories/${n.id}`, "PATCH", { allocated: Number(value).toFixed(2) }));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold">Structure budgétaire {year ?? ""}</h1>
        {isAdmin && (
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={() => setYearModal(true)}>+ Nouvelle année</button>
            {year !== null && <button className="btn-primary" onClick={addCategory}>+ Catégorie</button>}
          </div>
        )}
      </div>
      <p className="text-sm text-slate-600">Les enveloppes se saisissent uniquement sur les <b>pôles</b> (niveau 3). Les totaux des catégories et du budget global sont calculés automatiquement.</p>
      <ErrorBox msg={err} />
      {year !== null && !tree && !err && <Spinner />}
      {tree && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-slate-200"><tr><th className="th">Catégorie / pôle</th><th className="th text-right">Enveloppe allouée</th>{isAdmin && <th className="th text-right">Actions</th>}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {tree.children.map((c) => (
                <CategoryRows key={c.id} c={c} isAdmin={isAdmin} addSub={addSub} rename={rename} del={del} setAlloc={setAlloc} run={run} />
              ))}
              <tr className="bg-brand-600 text-white"><td className="td font-bold">BUDGET GLOBAL {year}</td><td className="td text-right font-bold">{fmt(tree.allocated)}</td>{isAdmin && <td />}</tr>
            </tbody>
          </table>
        </div>
      )}
      {yearModal && <YearModal years={years} onClose={() => setYearModal(false)} onCreated={async (y) => { setYearModal(false); await refreshYears(); setYear(y); }} />}
    </div>
  );
}

interface RowsProps {
  c: Node; isAdmin: boolean; addSub: (id: number) => void; rename: (k: Kind, n: Node) => void; del: (k: Kind, n: Node) => void;
  setAlloc: (n: Node, v: string) => void; run: (fn: () => Promise<unknown>) => void;
}

function CategoryRows({ c, isAdmin, addSub, rename, del, setAlloc, run }: RowsProps) {
  return (
    <>
      <tr className="bg-slate-50">
        <td className="td font-semibold">{c.name}{!c.active && <em className="ml-2 text-xs font-normal text-slate-400">(désactivée)</em>}</td>
        <td className="td text-right font-semibold">{fmt(c.allocated)}</td>
        {isAdmin && (
          <td className="td space-x-1 text-right">
            <button className="btn-ghost" onClick={() => addSub(c.id!)}>+ Pôle</button>
            <button className="btn-ghost" onClick={() => rename("categories", c)}>Renommer</button>
            <button className="btn-ghost" onClick={() => run(() => api(`/categories/${c.id}`, "PATCH", { active: !c.active }))}>{c.active ? "Désactiver" : "Réactiver"}</button>
            <button className="btn-danger" onClick={() => del("categories", c)}>Supprimer</button>
          </td>
        )}
      </tr>
      {c.children.map((s) => {
        const editable = s.active && c.active;
        return (
          <tr key={s.id} className={s.active ? "" : "text-slate-400"}>
            <td className="td pl-10">{s.name}{!s.active && <em className="ml-2 text-xs">(désactivé)</em>}</td>
            <td className="td text-right">
              {isAdmin ? (
                <input key={`${s.id}-${s.allocated}`} className="input w-36 text-right" type="number" min="0" step="0.01"
                  defaultValue={editable ? s.allocated : ""} placeholder={editable ? "" : "inactif"} disabled={!editable}
                  aria-label={`Enveloppe ${s.name}`} onBlur={(e) => setAlloc(s, e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()} />
              ) : fmt(s.allocated)}
            </td>
            {isAdmin && (
              <td className="td space-x-1 text-right">
                <button className="btn-ghost" onClick={() => rename("subcategories", s)}>Renommer</button>
                <button className="btn-ghost" onClick={() => run(() => api(`/subcategories/${s.id}`, "PATCH", { active: !s.active }))}>{s.active ? "Désactiver" : "Réactiver"}</button>
                <button className="btn-danger" onClick={() => del("subcategories", s)}>Supprimer</button>
              </td>
            )}
          </tr>
        );
      })}
    </>
  );
}

function YearModal({ years, onClose, onCreated }: { years: number[]; onClose: () => void; onCreated: (y: number) => void }) {
  const [year, setYear] = useState(String((years[0] ?? new Date().getFullYear() - 1) + 1));
  const [from, setFrom] = useState(years[0] ? String(years[0]) : "");
  const [carry, setCarry] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await api("/years", "POST", { year: Number(year), clone_from_year: from ? Number(from) : null, carry_amounts: carry });
      onCreated(Number(year));
    } catch (x: any) { setErr(x.message); }
  }
  return (
    <Modal title="Nouvelle année budgétaire" onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <Field label="Année civile"><input className="input" type="number" min="2000" max="2100" required value={year} onChange={(e) => setYear(e.target.value)} /></Field>
        {years.length > 0 && (
          <>
            <Field label="Cloner l'arborescence depuis" hint="Seuls les catégories et pôles actifs sont reconduits.">
              <select className="input" value={from} onChange={(e) => setFrom(e.target.value)}>
                <option value="">— Partir de zéro —</option>
                {years.map((y) => <option key={y}>{y}</option>)}
              </select>
            </Field>
            {from && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={carry} onChange={(e) => setCarry(e.target.checked)} />Reconduire aussi les montants des enveloppes</label>}
          </>
        )}
        <ErrorBox msg={err} />
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Annuler</button><button className="btn-primary">Créer</button></div>
      </form>
    </Modal>
  );
}
