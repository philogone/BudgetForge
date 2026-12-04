import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { api, fetchFile, fmt, num, upload } from "../api";
import { useApp } from "../context";
import { STATUS_LABEL, type Attachment, type Expense, type Node, type Status } from "../types";
import { ErrorBox, Field, Modal, Spinner } from "../ui";

const RATES = ["20.00", "10.00", "5.50", "0.00"];
const STATUS_STYLE: Record<Status, string> = {
  PREVISIONNEL: "bg-slate-100 text-slate-700",
  ENGAGE: "bg-amber-100 text-amber-800",
  FACTURE: "bg-emerald-100 text-emerald-800",
};
const round2 = (n: number) => (Math.round((n + Number.EPSILON) * 100) / 100).toFixed(2);

export default function Expenses() {
  const { year, isAdmin } = useApp();
  const [rows, setRows] = useState<Expense[] | null>(null);
  const [tree, setTree] = useState<Node | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [cat, setCat] = useState("");
  const [sub, setSub] = useState("");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<Expense | "new" | null>(null);

  const load = useCallback(async () => {
    const p = new URLSearchParams();
    if (cat) p.set("category_id", cat);
    if (sub) p.set("subcategory_id", sub);
    if (status) p.set("status", status);
    if (q) p.set("q", q);
    try {
      const [r, t] = await Promise.all([api<Expense[]>(`/years/${year}/expenses?${p}`), api<{ total: Node }>(`/budgets/${year}`)]);
      setRows(r); setTree(t.total); setErr(null);
    } catch (e: any) { setErr(e.message); }
  }, [year, cat, sub, status, q]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);

  const subs = useMemo(() => tree?.children.find((c) => String(c.id) === cat)?.children ?? [], [tree, cat]);
  const total = useMemo(
    () => (rows ?? []).reduce((a, e) => ({ ht: a.ht + num(e.montant_ht), tva: a.tva + num(e.montant_tva), ttc: a.ttc + num(e.montant_ttc) }), { ht: 0, tva: 0, ttc: 0 }),
    [rows],
  );

  async function remove(e: Expense) {
    if (!confirm(`Supprimer la dépense « ${e.label} » et ses justificatifs ?`)) return;
    try { await api(`/expenses/${e.id}`, "DELETE"); load(); } catch (x: any) { setErr(x.message); }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold">Dépenses {year}</h1>
        {isAdmin && <button className="btn-primary" onClick={() => setEdit("new")}>+ Nouvelle dépense</button>}
      </div>
      <div className="card grid gap-3 md:grid-cols-4">
        <Field label="Catégorie">
          <select className="input" value={cat} onChange={(e) => { setCat(e.target.value); setSub(""); }}>
            <option value="">Toutes</option>{tree?.children.map((c) => <option key={c.id} value={c.id!}>{c.name}</option>)}
          </select>
        </Field>
        <Field label="Pôle">
          <select className="input" value={sub} onChange={(e) => setSub(e.target.value)} disabled={!cat}>
            <option value="">Tous</option>{subs.map((s) => <option key={s.id} value={s.id!}>{s.name}</option>)}
          </select>
        </Field>
        <Field label="Statut">
          <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Tous</option>
            {(Object.keys(STATUS_LABEL) as Status[]).map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
          </select>
        </Field>
        <Field label="Recherche"><input className="input" placeholder="libellé, fournisseur, n° facture" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
      </div>
      <ErrorBox msg={err} />
      {!rows ? <Spinner /> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-slate-200"><tr>
              <th className="th">Date</th><th className="th">Libellé</th><th className="th">Catégorie › pôle</th><th className="th">Fournisseur</th><th className="th">Statut</th>
              <th className="th text-right">HT</th><th className="th text-right">TVA</th><th className="th text-right">TTC</th><th className="th">PDF</th><th className="th" /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.length === 0 && <tr><td className="td text-slate-500" colSpan={10}>Aucune dépense.</td></tr>}
              {rows.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50">
                  <td className="td whitespace-nowrap">{new Date(e.expense_date).toLocaleDateString("fr-FR")}</td>
                  <td className="td"><div className="font-medium">{e.label}</div>{e.invoice_number && <div className="text-xs text-slate-500">N° {e.invoice_number}</div>}</td>
                  <td className="td text-xs">{e.category} › {e.subcategory}</td>
                  <td className="td">{e.supplier}</td>
                  <td className="td"><span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[e.status]}`}>{STATUS_LABEL[e.status]}</span></td>
                  <td className="td text-right">{fmt(e.montant_ht)}</td>
                  <td className="td text-right">{fmt(e.montant_tva)} <span className="text-xs text-slate-400">({num(e.taux_tva)}%)</span></td>
                  <td className="td text-right font-medium">{fmt(e.montant_ttc)}</td>
                  <td className="td">
                    {e.has_pdf ? <span className="text-emerald-700">📎 {e.attachments.length}</span>
                      : e.status === "FACTURE" ? <span className="text-red-600" title="Facturé sans justificatif">⚠ manquant</span>
                      : <span className="text-slate-300">—</span>}
                  </td>
                  <td className="td whitespace-nowrap text-right">
                    <button className="btn-ghost" onClick={() => setEdit(e)}>{isAdmin ? "Modifier" : "Détail"}</button>{" "}
                    {isAdmin && <button className="btn-danger" aria-label="Supprimer" onClick={() => remove(e)}>✕</button>}
                  </td>
                </tr>
              ))}
            </tbody>
            {rows.length > 0 && (
              <tfoot className="border-t-2 border-slate-300 bg-slate-50 font-semibold"><tr>
                <td className="td" colSpan={5}>Total ({rows.length})</td>
                <td className="td text-right">{fmt(total.ht)}</td><td className="td text-right">{fmt(total.tva)}</td><td className="td text-right">{fmt(total.ttc)}</td><td colSpan={2} />
              </tr></tfoot>
            )}
          </table>
        </div>
      )}
      {edit && tree && (
        <ExpenseModal expense={edit === "new" ? null : edit} tree={tree} year={year!} readOnly={!isAdmin}
          onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} onChanged={load} />
      )}
    </div>
  );
}

interface ModalProps {
  expense: Expense | null; tree: Node; year: number; readOnly: boolean;
  onClose: () => void; onSaved: () => void; onChanged: () => void;
}

function ExpenseModal({ expense, tree, year, readOnly, onClose, onSaved, onChanged }: ModalProps) {
  const subOptions = tree.children.flatMap((c) =>
    c.children
      .filter((s) => (s.active && c.active) || s.id === expense?.subcategory_id)
      .map((s) => ({ id: s.id!, label: `${c.name} › ${s.name}` })),
  );
  const [f, setF] = useState({
    subcategory_id: String(expense?.subcategory_id ?? subOptions[0]?.id ?? ""),
    label: expense?.label ?? "", supplier: expense?.supplier ?? "",
    expense_date: expense?.expense_date ?? `${year}-${new Date().toISOString().slice(5, 10)}`,
    invoice_number: expense?.invoice_number ?? "", comment: expense?.comment ?? "",
    status: (expense?.status ?? "PREVISIONNEL") as Status,
    montant_ht: expense?.montant_ht ?? "", taux_tva: expense?.taux_tva ?? "20.00",
  });
  const [tvaManual, setTvaManual] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState<Expense | null>(expense);
  const [busy, setBusy] = useState(false);

  const ht = num(f.montant_ht || 0);
  const rate = num(f.taux_tva || 0);
  const tvaAuto = round2((ht * rate) / 100);
  const tva = tvaManual ?? tvaAuto;
  const ttc = round2(ht + num(tva));
  const set = (k: string, v: string) => setF((p) => ({ ...p, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null); setBusy(true);
    const body: Record<string, unknown> = { ...f, subcategory_id: Number(f.subcategory_id), montant_ht: round2(ht), taux_tva: round2(rate) };
    if (tvaManual !== null && tvaManual !== tvaAuto) body.montant_tva = round2(num(tvaManual));
    try {
      if (saved) { await api<Expense>(`/expenses/${saved.id}`, "PATCH", body); onSaved(); }
      else { setSaved(await api<Expense>("/expenses", "POST", body)); onChanged(); } // reste ouvert pour joindre les PDF
    } catch (x: any) { setErr(x.message); }
    setBusy(false);
  }

  async function refresh() { if (saved) setSaved(await api<Expense>(`/expenses/${saved.id}`)); onChanged(); }
  async function onFiles(files: FileList | null) {
    if (!files?.length || !saved) return;
    setErr(null);
    try {
      const res = await upload<Attachment[]>(`/expenses/${saved.id}/attachments`, files);
      const dup = res.find((a) => a.duplicate_of_expense_id);
      await refresh();
      if (dup) setErr(`Attention : « ${dup.original_name} » est déjà rattaché à la dépense n°${dup.duplicate_of_expense_id}.`);
    } catch (x: any) { setErr(x.message); }
  }

  const justCreated = !expense && !!saved;
  return (
    <Modal title={readOnly ? "Détail de la dépense" : expense ? "Modifier la dépense" : "Nouvelle dépense"} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
        <fieldset disabled={readOnly || justCreated} className="contents">
          <div className="md:col-span-2"><Field label="Catégorie › pôle"><select className="input" required value={f.subcategory_id} onChange={(e) => set("subcategory_id", e.target.value)}>{subOptions.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></Field></div>
          <div className="md:col-span-2"><Field label="Libellé"><input className="input" required maxLength={255} value={f.label} onChange={(e) => set("label", e.target.value)} /></Field></div>
          <Field label="Fournisseur"><input className="input" value={f.supplier} onChange={(e) => set("supplier", e.target.value)} /></Field>
          <Field label="N° de facture"><input className="input" value={f.invoice_number} onChange={(e) => set("invoice_number", e.target.value)} /></Field>
          <Field label="Date de dépense" hint={`Doit appartenir à ${year}`}><input className="input" type="date" required min={`${year}-01-01`} max={`${year}-12-31`} value={f.expense_date} onChange={(e) => set("expense_date", e.target.value)} /></Field>
          <Field label="Statut"><select className="input" value={f.status} onChange={(e) => set("status", e.target.value)}>{(Object.keys(STATUS_LABEL) as Status[]).map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}</select></Field>
          <Field label="Montant HT (€)"><input className="input" type="number" step="0.01" min="0" required value={f.montant_ht} onChange={(e) => { set("montant_ht", e.target.value); setTvaManual(null); }} /></Field>
          <Field label="Taux de TVA (%)" hint="Choisissez un taux ou saisissez-le librement">
            <div className="flex gap-2">
              <select className="input w-28" value={RATES.includes(f.taux_tva) ? f.taux_tva : ""} onChange={(e) => { if (e.target.value) { set("taux_tva", e.target.value); setTvaManual(null); } }}>
                {RATES.map((r) => <option key={r} value={r}>{r.replace(".", ",")} %</option>)}<option value="">Autre…</option>
              </select>
              <input className="input" type="number" step="0.01" min="0" max="100" value={f.taux_tva} onChange={(e) => { set("taux_tva", e.target.value); setTvaManual(null); }} aria-label="Taux libre" />
            </div>
          </Field>
          <Field label="Montant TVA (€)" hint={tvaManual !== null && tvaManual !== tvaAuto ? `Ajusté (calculé : ${tvaAuto}) — écart max. 1 €` : "Calculé automatiquement, modifiable (arrondi facture)"}>
            <input className="input" type="number" step="0.01" min="0" value={tva} onChange={(e) => setTvaManual(e.target.value)} />
          </Field>
          <Field label="Montant TTC (€)"><input className="input bg-slate-100 font-semibold" readOnly value={ttc} /></Field>
          <div className="md:col-span-2"><Field label="Commentaire"><textarea className="input" rows={2} value={f.comment} onChange={(e) => set("comment", e.target.value)} /></Field></div>
        </fieldset>
        <div className="md:col-span-2"><ErrorBox msg={err} /></div>
        {!readOnly && !justCreated && (
          <div className="flex justify-end gap-2 md:col-span-2">
            <button type="button" className="btn-ghost" onClick={onClose}>Annuler</button>
            <button className="btn-primary" disabled={busy}>{expense ? "Enregistrer" : "Créer la dépense"}</button>
          </div>
        )}
      </form>

      {saved && (
        <section className="mt-5 border-t border-slate-200 pt-4">
          <h3 className="mb-2 font-semibold">Justificatifs PDF {justCreated && <span className="text-sm font-normal text-emerald-700">— dépense créée, vous pouvez joindre les factures</span>}</h3>
          <ul className="mb-3 divide-y divide-slate-100 text-sm">
            {saved.attachments.length === 0 && <li className="py-1 text-slate-500">Aucun justificatif.</li>}
            {saved.attachments.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2 py-1.5">
                <span>📄 {a.original_name} <span className="text-xs text-slate-400">({Math.max(1, Math.round(a.size / 1024))} Ko · SHA-256 {a.sha256.slice(0, 8)}…)</span></span>
                <span className="space-x-1 whitespace-nowrap">
                  <button className="btn-ghost" onClick={() => fetchFile(`/attachments/${a.id}/download?inline=true`, a.original_name, "open").catch((x) => setErr(x.message))}>Aperçu</button>
                  <button className="btn-ghost" onClick={() => fetchFile(`/attachments/${a.id}/download`, a.original_name, "save").catch((x) => setErr(x.message))}>Télécharger</button>
                  {!readOnly && <button className="btn-danger" aria-label="Supprimer le justificatif" onClick={async () => { if (confirm("Supprimer ce justificatif ?")) { await api(`/attachments/${a.id}`, "DELETE"); refresh(); } }}>✕</button>}
                </span>
              </li>
            ))}
          </ul>
          {!readOnly && <input type="file" accept="application/pdf,.pdf" multiple onChange={(e) => { onFiles(e.target.files); e.target.value = ""; }} className="text-sm" aria-label="Ajouter des justificatifs PDF" />}
          {justCreated && <div className="mt-4 text-right"><button className="btn-primary" onClick={onClose}>Terminer</button></div>}
        </section>
      )}
    </Modal>
  );
}
