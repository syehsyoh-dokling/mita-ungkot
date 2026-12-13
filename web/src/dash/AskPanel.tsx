/* A question typed or spoken, answered from the computed week. */
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Icon } from "../brand";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { localAnswer, savedFacts } from "../localmodel";
import type { AdviceBody, AskAnswer } from "../types";

interface Recognition {
  lang: string;
  interimResults: boolean;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: () => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
}
const speech = () => {
  const w = window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
};

export function AskPanel({ trip }: { trip: AdviceBody | null }) {
  const { t, lang } = useI18n();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<(AskAnswer & { asked: string; lang: string }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [micFailed, setMicFailed] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const mic = useRef<Recognition | null>(null);
  const Listener = speech();
  useEffect(() => () => mic.current?.stop(), []);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const asked = question.trim();
    if ((!trip && navigator.onLine) || asked.length < 2 || busy) return;
    setBusy(true); setError(null); setAnswer(null);
    const onPhone = async () => {
      const local = await localAnswer(asked, savedFacts(), lang).catch(() => null);
      if (!local) return false;
      setAnswer({ answer: local.text, source: "model", model: `${local.model} · ${t("onPhone")}`, asked, lang } as AskAnswer & { asked: string; lang: string });
      return true;
    };
    try {
      if (!navigator.onLine && (await onPhone())) return;
      setAnswer({ ...(await api.ask(asked, trip!)), asked, lang });
    } catch (err) {
      if (!(await onPhone())) setError(err);
    } finally {
      setBusy(false);
    }
  };
  const listen = () => {
    if (!Listener) return;
    if (listening) { mic.current?.stop(); return; }
    const r = new Listener();
    r.lang = lang === "id" ? "id-ID" : "en-US";
    r.interimResults = false;
    r.onresult = (e) => setQuestion(e.results[0][0].transcript.slice(0, 300));
    r.onerror = () => setMicFailed(true);
    r.onend = () => setListening(false);
    mic.current = r;
    setMicFailed(false);
    setListening(true);
    r.start();
  };

  return (
    <div className="h-card d-ask" id="ask">
      <form onSubmit={send}>
        <label htmlFor="ask-q">{t("askLabel")}</label>
        <textarea id="ask-q" rows={2} maxLength={300} value={question} placeholder={t("askPlaceholder")} onChange={(e) => setQuestion(e.target.value)} />
        <div className="d-ask-row">
          {Listener && (
            <button type="button" className={`d-mic ${listening ? "on" : ""}`} aria-pressed={listening} aria-label={t(listening ? "micStop" : "micStart")} onClick={listen}>
              <Icon name="mic" />
            </button>
          )}
          <button className="h-again" disabled={(!trip && navigator.onLine) || busy || question.trim().length < 2}>{t(busy ? "asking" : "askSend")}<Icon name="arrow" /></button>
        </div>
      </form>
      {listening && <p className="h-hint" role="status">{t("micListening")}</p>}
      {micFailed && <p className="h-warn" role="alert">{t("micError")}</p>}
      {!trip && <p className="h-hint">{t("askNeedPlace")}</p>}
      {busy && <p className="h-hint" role="status"><span className="spinner d-spin" />{t("askingNote")}</p>}
      {answer && answer.lang === lang && (
        <div className="d-answer" role="status">
          <b>{answer.asked}</b>
          <p>{answer.answer}</p>
          <small><Icon name={answer.source === "model" ? "spark" : "shield"} size={14} />{answer.source === "model" ? t("byModel", { m: answer.model ?? "-" }) : t("byRules")}</small>
        </div>
      )}
      <ErrorNote error={error} />
    </div>
  );
}
