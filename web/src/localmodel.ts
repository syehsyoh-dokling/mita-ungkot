/* The phone's own language model (Android app only): what the phone can carry, the model files, and offline answers.
   The model only words answers; whether to sail always comes from the engine. */
import { REPO } from "./pages/Download";

export interface DeviceSpec { ramMb: number; freeRamMb: number; freeStorageMb: number; sdk: number; android: string; abis: string[]; cores: number; model: string }
export interface LocalModel { id: "small" | "large"; file: string; name: string; sizeMb: number; sha256: string; minRamMb: number; minFreeMb: number; licence: string }
interface Plugin {
  device(): Promise<DeviceSpec>;
  installed(): Promise<{ files: { name: string; bytes: number }[] }>;
  download(o: { url: string; name: string; sha256: string }): Promise<{ name: string; bytes: number }>;
  remove(o: { name: string }): Promise<void>;
  generate(o: { name: string; prompt: string; maxTokens?: number }): Promise<{ text: string; ms: number }>;
  addListener(event: "progress", cb: (p: { name: string; done: number; total: number }) => void): Promise<{ remove: () => void }> | { remove: () => void };
}

/** both files live in the app's GitHub release, next to the APK */
export const MODEL_TAG = "v1.0.0-hackathon";
export const MODELS: LocalModel[] = [
  { id: "small", file: "mita-small-qwen2.5-0.5b-q8.task", name: "Qwen2.5 0.5B Instruct", sizeMb: 547, sha256: "e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2", minRamMb: 3400, minFreeMb: 1500, licence: "Apache-2.0" },
  { id: "large", file: "mita-large-qwen2.5-1.5b-q8.task", name: "Qwen2.5 1.5B Instruct", sizeMb: 1598, sha256: "8d867a7c93a6acf2892f08e0174e2f6f351ad256b7e3cfb6d6cd9c89794b42e0", minRamMb: 5400, minFreeMb: 3200, licence: "Apache-2.0" },
];
/** Android 10, 64-bit ARM: the lowest the on-device runtime supports */
export const MIN_SDK = 29;
export const modelUrl = (m: LocalModel) => `${REPO}/releases/download/${MODEL_TAG}/${m.file}`;

const cap = () => (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean; Plugins?: { LocalModel?: Plugin } } }).Capacitor;
export const plugin = (): Plugin | null => (cap()?.isNativePlatform?.() ? cap()?.Plugins?.LocalModel ?? null : null);

export type Fit = { kind: "all" | "small" | "none"; models: LocalModel[]; missing: string[] };

/** which models this phone can run; "none" lists what it lacks against the smallest model */
export function fitFor(d: DeviceSpec): Fit {
  const arm64 = d.abis.includes("arm64-v8a");
  const base = arm64 && d.sdk >= MIN_SDK;
  const ok = MODELS.filter((m) => base && d.ramMb >= m.minRamMb && d.freeStorageMb + installedMb(m) >= m.minFreeMb);
  const small = MODELS[0];
  const missing: string[] = [];
  if (!arm64) missing.push("arm64");
  if (d.sdk < MIN_SDK) missing.push("android");
  if (d.ramMb < small.minRamMb) missing.push("ram");
  if (d.freeStorageMb < small.minFreeMb) missing.push("storage");
  return { kind: ok.length === MODELS.length ? "all" : ok.length ? "small" : "none", models: ok, missing };
}
let installedCache: Record<string, number> = {};
const installedMb = (m: LocalModel) => (installedCache[m.file] ?? 0) / 1048576;

export async function installedModels(): Promise<Record<string, number>> {
  const p = plugin();
  if (!p) return {};
  const { files } = await p.installed();
  installedCache = Object.fromEntries(files.map((f) => [f.name, f.bytes]));
  return installedCache;
}

/** the biggest installed model that this phone can run */
export async function bestInstalled(): Promise<LocalModel | null> {
  const p = plugin();
  if (!p) return null;
  const have = await installedModels();
  const fit = fitFor(await p.device());
  return [...fit.models].reverse().find((m) => have[m.file]) ?? null;
}

/** an offline answer from the phone's model, grounded in the facts saved on the phone */
export async function localAnswer(question: string, facts: string, lang: string): Promise<{ text: string; model: string } | null> {
  const p = plugin();
  const m = await bestInstalled();
  if (!p || !m) return null;
  const language = lang === "id" ? "Indonesian" : "English";
  const system = `You are Mita, a fishing-trip helper. Answer in ${language}, in at most four short sentences, using only the facts below. `
    + "Never say it is safe to sail unless the facts say the day is fit; if the facts do not answer the question, say so. Facts:\n" + facts;
  const prompt = `<|im_start|>system\n${system}<|im_end|>\n<|im_start|>user\n${question}<|im_end|>\n<|im_start|>assistant\n`;
  const { text } = await p.generate({ name: m.file, prompt, maxTokens: 1024 });
  return { text: text.replace(/<\|im_end\|>[\s\S]*$/, "").trim(), model: m.name };
}

/** what the phone knows without signal: the saved sea conditions and plan */
export function savedFacts(): string {
  const out: string[] = [];
  try {
    const sea = JSON.parse(localStorage.getItem("mitaungkot.sea") ?? "null");
    if (sea) {
      out.push(`Place: ${sea.place ?? "landing site"}. Data saved at ${sea.generated_at}.`);
      for (const d of (sea.days ?? []).slice(0, 4)) {
        const h = d.here ?? {};
        out.push(`${d.date}: waves up to ${h.wave_height ?? "?"} m, wind up to ${h.wind_speed ?? "?"} m/s, gusts ${h.wind_gust ?? "?"} m/s, current ${h.current_ms ?? "?"} m/s, rain ${h.rain ?? "?"} mm, thunderstorm ${d.thunder_here ? "possible" : "not expected"}.`);
      }
    }
    const plan = JSON.parse(localStorage.getItem("mitaungkot.plan") ?? "null");
    if (plan?.points?.length) out.push(`Planned fish points: ${plan.points.length}${plan.date ? `, date ${plan.date}` : ""}.`);
  } catch { /* nothing saved */ }
  return out.join("\n") || "No sea data is saved on this phone yet.";
}
