import { useState, type FormEvent } from "react";
import { login, setToken } from "../api";
import { useApp } from "../context";
import { ErrorBox, Field } from "../ui";

export default function Login() {
  const { reloadUser } = useApp();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      setToken(await login(email, password));
      await reloadUser();
    } catch (e: any) { setErr(e.message); }
    setBusy(false);
  }
  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-4">
        <h1 className="text-2xl font-bold text-brand-600">BudgetForge</h1>
        <p className="text-sm text-slate-600">Pilotage du budget IT</p>
        <Field label="E-mail"><input className="input" type="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Mot de passe"><input className="input" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <ErrorBox msg={err} />
        <button className="btn-primary w-full justify-center" disabled={busy}>{busy ? "Connexion…" : "Se connecter"}</button>
      </form>
    </div>
  );
}
