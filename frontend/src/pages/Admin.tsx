import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useApp } from "../context";
import type { ApiKey, Role, User } from "../types";
import { ErrorBox, Field, Modal } from "../ui";

export default function Admin() {
  const { user: me } = useApp();
  const [users, setUsers] = useState<User[]>([]);
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [newUser, setNewUser] = useState(false);
  const [newKey, setNewKey] = useState<ApiKey | null>(null);
  const [form, setForm] = useState({ email: "", full_name: "", password: "", role: "LECTEUR" as Role });
  const [keyName, setKeyName] = useState("");

  const load = useCallback(async () => {
    try {
      const [u, k] = await Promise.all([api<User[]>("/users"), api<ApiKey[]>("/api-keys")]);
      setUsers(u); setKeys(k);
    } catch (e: any) { setErr(e.message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (fn: () => Promise<unknown>) => { try { await fn(); setErr(null); await load(); } catch (e: any) { setErr(e.message); } };

  async function createUser(e: FormEvent) {
    e.preventDefault();
    try {
      await api("/users", "POST", form);
      setNewUser(false); setForm({ email: "", full_name: "", password: "", role: "LECTEUR" }); setErr(null); load();
    } catch (x: any) { setErr(x.message); }
  }
  function createKey(e: FormEvent) {
    e.preventDefault();
    run(async () => { setNewKey(await api<ApiKey>("/api-keys", "POST", { name: keyName })); setKeyName(""); });
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">Administration</h1>
      <ErrorBox msg={err} />

      <section className="card space-y-3">
        <div className="flex items-center justify-between"><h2 className="font-semibold">Utilisateurs</h2><button className="btn-primary" onClick={() => setNewUser(true)}>+ Utilisateur</button></div>
        <div className="overflow-x-auto"><table className="w-full">
          <thead className="border-b"><tr><th className="th">E-mail</th><th className="th">Nom</th><th className="th">Rôle</th><th className="th">Actif</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="td">{u.email}</td><td className="td">{u.full_name}</td>
                <td className="td"><select className="input w-44" value={u.role} onChange={(e) => run(() => api(`/users/${u.id}`, "PATCH", { role: e.target.value }))}>
                  <option value="ADMIN_GESTIONNAIRE">Gestionnaire (admin)</option><option value="LECTEUR">Lecteur</option></select></td>
                <td className="td"><input type="checkbox" checked={u.active} aria-label={`Actif ${u.email}`} onChange={(e) => run(() => api(`/users/${u.id}`, "PATCH", { active: e.target.checked }))} /></td>
                <td className="td space-x-1 text-right">
                  <button className="btn-ghost" onClick={() => { const p = prompt(`Nouveau mot de passe pour ${u.email} (8 caractères min.) :`); if (p) run(() => api(`/users/${u.id}`, "PATCH", { password: p })); }}>Mot de passe</button>
                  {u.id !== me?.id && <button className="btn-danger" onClick={() => confirm(`Supprimer ${u.email} ?`) && run(() => api(`/users/${u.id}`, "DELETE"))}>Supprimer</button>}
                </td>
              </tr>))}
          </tbody></table></div>
      </section>

      <section className="card space-y-3">
        <h2 className="font-semibold">Clés API (API externe en lecture seule)</h2>
        <form onSubmit={createKey} className="flex flex-wrap items-end gap-2">
          <div className="w-72"><Field label="Nom de l'application"><input className="input" required value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="ex : ERP financier" /></Field></div>
          <button className="btn-primary">Générer une clé</button>
        </form>
        <div className="overflow-x-auto"><table className="w-full">
          <thead className="border-b"><tr><th className="th">Nom</th><th className="th">Préfixe</th><th className="th">Créée</th><th className="th">Dernier usage</th><th className="th">État</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {keys.length === 0 && <tr><td className="td text-slate-500" colSpan={6}>Aucune clé.</td></tr>}
            {keys.map((k) => (
              <tr key={k.id}>
                <td className="td">{k.name}</td><td className="td font-mono text-xs">{k.prefix}…</td>
                <td className="td">{new Date(k.created_at).toLocaleDateString("fr-FR")}</td>
                <td className="td">{k.last_used_at ? new Date(k.last_used_at).toLocaleString("fr-FR") : "—"}</td>
                <td className="td">{k.active ? <span className="text-emerald-700">Active</span> : <span className="text-slate-400">Révoquée</span>}</td>
                <td className="td text-right">{k.active && <button className="btn-danger" onClick={() => confirm(`Révoquer la clé « ${k.name} » ? Les applications qui l'utilisent perdront l'accès.`) && run(() => api(`/api-keys/${k.id}`, "DELETE"))}>Révoquer</button>}</td>
              </tr>))}
          </tbody></table></div>
      </section>

      {newUser && (
        <Modal title="Nouvel utilisateur" onClose={() => setNewUser(false)}>
          <form onSubmit={createUser} className="space-y-3">
            <Field label="E-mail"><input className="input" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Nom complet"><input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
            <Field label="Mot de passe" hint="8 caractères minimum"><input className="input" type="password" minLength={8} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></Field>
            <Field label="Rôle"><select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}><option value="LECTEUR">Lecteur</option><option value="ADMIN_GESTIONNAIRE">Gestionnaire (admin)</option></select></Field>
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setNewUser(false)}>Annuler</button><button className="btn-primary">Créer</button></div>
          </form>
        </Modal>)}

      {newKey?.key && (
        <Modal title="Clé API générée" onClose={() => setNewKey(null)}>
          <p className="mb-2 text-sm">Copiez cette clé maintenant : <b>elle ne sera plus jamais affichée</b> (seule son empreinte est conservée).</p>
          <input readOnly className="input font-mono" value={newKey.key} onFocus={(e) => e.target.select()} />
          <div className="mt-3 flex justify-end gap-2">
            <button className="btn-ghost" onClick={() => navigator.clipboard?.writeText(newKey.key!)}>Copier</button>
            <button className="btn-primary" onClick={() => setNewKey(null)}>J'ai copié la clé</button></div>
        </Modal>)}
    </div>
  );
}
