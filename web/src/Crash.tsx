/* Last line of defence: an error anywhere in the app shows a message and a way out instead of a blank screen. */
import { Component, type ReactNode } from "react";

interface State { error: Error | null }

export class CrashGuard extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error("app crashed", error);
  }

  render() {
    if (!this.state.error) return this.props.children;
    const id = (localStorage.getItem("mita.lang") ?? navigator.language ?? "id").startsWith("en") ? "en" : "id";
    const text = id === "en"
      ? { title: "Something went wrong", body: "The app hit an error. Your saved plans are kept on the phone.", again: "Open again" }
      : { title: "Terjadi kesalahan", body: "Aplikasi mengalami galat. Rencana yang tersimpan tetap aman di HP.", again: "Buka lagi" };
    return (
      <div className="crash" role="alert">
        <h1>{text.title}</h1>
        <p>{text.body}</p>
        <pre>{String(this.state.error.message).slice(0, 300)}</pre>
        <button type="button" className="primary" onClick={() => { this.setState({ error: null }); window.location.assign("/dashboard"); }}>{text.again}</button>
      </div>
    );
  }
}
