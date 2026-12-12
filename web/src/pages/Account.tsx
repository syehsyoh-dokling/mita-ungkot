import { useState } from "react";
import { api } from "../api";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { useSession } from "../state";

export function Account() {
  const { t } = useI18n();
  const { user, signIn, signOut } = useSession();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (user) {
    return (
      <section className="card">
        <p>{t("hello")}, <b>{user.name}</b> ({user.email})</p>
        <button className="secondary" onClick={signOut}>{t("signOut")}</button>
      </section>
    );
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = mode === "in" ? await api.login(email, password) : await api.register(name, email, password);
      signIn(res.access_token, res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <form className="card" onSubmit={submit}>
      <h2>{mode === "in" ? t("signIn") : t("signUp")}</h2>
      {mode === "up" && <label>{t("name")}<input value={name} onChange={(e) => setName(e.target.value)} required /></label>}
      <label>{t("email")}<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" /></label>
      <label>{t("password")}<input type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete={mode === "in" ? "current-password" : "new-password"} /></label>
      <button className="primary">{mode === "in" ? t("signIn") : t("signUp")}</button>
      <button type="button" className="link" onClick={() => setMode(mode === "in" ? "up" : "in")}>{mode === "in" ? t("signUp") : t("signIn")}</button>
      <ErrorNote error={error} />
    </form>
  );
}
