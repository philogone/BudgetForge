import { useEffect, useState } from "react";
import { api, fetchFile } from "../api";
import { useApp } from "../context";
import type { Node } from "../types";
import { ErrorBox } from "../ui";

export default function Exports() {
  const { year } = useApp();
  const [tree, setTree] = useState<Node | null>(null);
  const [cat, setCat] = useState("");
  const [sub, setSub] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    api<{ total: Node }>(`/budgets/${year}`).then((r) => setTree(r.total)).catch((e) => setErr(e.message));
    setCat(""); setSub("");
  }, [year]);
  const subs = tree?.children.find((c) => String(c.id) === cat)?.children ?? [];

  async function dl(key: string, path: string, name: string) {
    setBusy(key); setErr(null);
    try { await fetchFile(path, name, "save"); } catch (e: any) { setErr(e.message); }
    setBusy(null);
  }
  const filter = sub ? `?subcategory_id=${sub}` : cat ? `?category_id=${cat}` : "";
  const scopeLabel = sub ? "du pôle sélectionné" : cat ? "de la catégorie sélectionnée" : "du budget global";
  const pdfPath = sub ? `/exports/${year}/subcategories/${sub}.pdf` : cat ? `/exports/${year}/categories/${cat}.pdf` : `/exports/${year}/budget.pdf`;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Exports {year}</h1>
      <div className="card grid gap-3 md:grid-cols-2">
        <label className="block text-sm"><span className="mb-1 block font-medium">Périmètre : catégorie</span>
          <select className="input" value={cat} onChange={(e) => { setCat(e.target.value); setSub(""); }}>
            <option value="">Tout le budget</option>
            {tree?.children.map((c) => <option key={c.id} value={c.id!}>{c.name}</option>)}
          </select></label>
        <label className="block text-sm"><span className="mb-1 block font-medium">Pôle (optionnel)</span>
          <select className="input" value={sub} onChange={(e) => setSub(e.target.value)} disabled={!cat}>
            <option value="">Toute la catégorie</option>
            {subs.map((s) => <option key={s.id} value={s.id!}>{s.name}</option>)}
          </select></label>
      </div>
      <ErrorBox msg={err} />
      <div className="grid gap-4 md:grid-cols-2">
        <div className="card space-y-2">
          <h2 className="font-semibold">Rapport PDF</h2>
          <p className="text-sm text-slate-600">Page de garde, KPIs HT/TVA/TTC, synthèse par catégorie{sub || cat ? ", liste détaillée des dépenses et présence des justificatifs" : " et détail par pôle"}.</p>
          <button className="btn-primary" disabled={!!busy} onClick={() => dl("pdf", pdfPath, `budget_${year}.pdf`)}>{busy === "pdf" ? "Génération…" : `Télécharger le PDF ${scopeLabel}`}</button>
        </div>
        <div className="card space-y-2">
          <h2 className="font-semibold">Tableur des dépenses</h2>
          <p className="text-sm text-slate-600">Colonnes : année, catégorie, pôle, fournisseur, libellé, statut, date, n° facture, HT, taux, TVA, TTC, justificatif.</p>
          <div className="flex gap-2">
            <button className="btn-primary" disabled={!!busy} onClick={() => dl("xlsx", `/exports/${year}/expenses.xlsx${filter}`, `depenses_${year}.xlsx`)}>{busy === "xlsx" ? "…" : "XLSX"}</button>
            <button className="btn-ghost" disabled={!!busy} onClick={() => dl("csv", `/exports/${year}/expenses.csv${filter}`, `depenses_${year}.csv`)}>{busy === "csv" ? "…" : "CSV (;)"}</button>
          </div>
        </div>
      </div>
    </div>
  );
}
