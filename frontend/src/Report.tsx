import { useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { AreaChart, Area, ResponsiveContainer, Tooltip } from "recharts";
import {
  api,
  error,
  Head,
  Loading,
  Button,
  Go,
  useData,
  clock,
  Badge,
  type Entry,
} from "./shared";
import { Player } from "./Audio";
type Segment = {
  id: string;
  start: number;
  end: number;
  text: string;
  confidence: number;
};
type Flag = {
  id: string;
  start: number;
  kind: string;
  phrase: string;
  severity: number;
  explanation: string;
};
type Result = Entry & {
  linguistic_context?: {
    intent: string;
    entities: Record<string, number>;
    starts: number[];
  };
  scam_category: string;
  expires: string;
  playable: boolean;
  audio_id: string;
  language: string;
  segments: Segment[];
  flags: Flag[];
  report: {
    summary: string;
    risk_explanation: string;
    recommendations: string[];
    limitations: string;
  };
  metrics: {
    quality_metadata: { quality: string; clipping: number };
    additional_features: Record<string, number> & { energy: number[] };
    mean_pitch: number;
    pitch_variation: number;
    rms_energy: number;
    pause_duration: number;
    speech_rate: number;
    jitter: number;
    shimmer: number;
    mfcc_features: number[];
  };
};
function highlight(text: string, flags: Flag[]) {
  const matches = flags.map((f) =>
    f.phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
  );
  if (!matches.length) return text;
  return text
    .split(new RegExp("(" + matches.join("|") + ")", "gi"))
    .map((t, i) => (i % 2 ? <mark key={i}>{t}</mark> : t));
}
export function Report() {
  const { id } = useParams(),
    nav = useNavigate(),
    location = useLocation(),
    { data: d, err, reload } = useData<Result>("/reports/" + id);
  const [seek, jump] = useState<{ time: number }>(),
    [msg, set] = useState(location.state?.notify ? "Analysis complete." : "");
  if (!d) return <Loading err={err} />;
  if (!d.report) return <Go to={"/processing/" + id}>View progress</Go>;
  const m = d.metrics,
    r = d.report;
  const metrics = {
    "Speech rate (words/min)": m.speech_rate,
    "Pitch (Hz)": m.mean_pitch,
    "Pitch variation (SD, Hz)": m.pitch_variation,
    "RMS energy": m.rms_energy,
    "Pause duration (s)": m.pause_duration,
    Jitter: m.jitter,
    Shimmer: m.shimmer,
    ...m.additional_features,
  };
  return (
    <>
      <Head
        title="Call analysis report"
        sub={[d.file_name, clock(d.duration), d.description, d.language]
          .filter(Boolean)
          .join(" · ")}
      >
        <Go to="/upload">New analysis</Go>
      </Head>
      {msg && <p role="status">{msg}</p>}
      <div className="report stack">
        <div className="split scoregrid">
          <article className={"stack " + d.risk_level}>
            <small>OVERALL RISK SCORE</small>
            <strong>
              {d.risk_score ?? "—"}
              <span> /100</span>
            </strong>
            <Badge level={d.risk_level} />
            {d.risk_score != null && (
              <div className="meter">
                <i style={{ width: d.risk_score + "%" }} />
              </div>
            )}
            <p>
              {d.risk_level === "Inconclusive"
                ? "Insufficient reliable evidence."
                : "Provisional model score • not a probability"}
            </p>
          </article>
          <article className="stack">
            <h2>
              {d.flags.length
                ? "Why this call was flagged"
                : "Assessment summary"}
            </h2>
            <b>Possible category · {d.scam_category}</b>
            <p>{r.summary}</p>
            {d.linguistic_context && (
              <details>
                <summary>Experimental language analysis</summary>
                <p>Possible intent · {d.linguistic_context.intent}</p>
                <p>
                  Reviewed at{" "}
                  {d.linguistic_context.starts.map(clock).join(", ")}
                </p>
                <p>
                  Entity counts ·{" "}
                  {Object.entries(d.linguistic_context.entities)
                    .map(([k, v]) => k + " " + v)
                    .join(", ") || "None"}
                </p>
              </details>
            )}
            <div className={"notice " + d.risk_level}>{r.risk_explanation}</div>
            <small>{r.limitations}</small>
          </article>
        </div>
        <div className="split">
          <article className="stack">
            <div className="between">
              <h2>Transcript evidence</h2>
              <small>{d.flags.length} signals</small>
            </div>
            {d.playable ? (
              <Player source={"/api/audio/" + d.audio_id} seek={seek} />
            ) : (
              <p>
                Audio removed under your privacy settings. Timestamps are
                preserved.
              </p>
            )}
            {!d.segments.length && <p>No speech transcribed.</p>}
            <div className="transcript stack">
              {d.segments.map((s) => {
                const flags = d.flags.filter((f) => f.start === s.start);
                return (
                  <section key={s.id}>
                    <button
                      disabled={!d.playable}
                      onClick={() => jump({ time: s.start })}
                    >
                      {clock(s.start)} – {clock(s.end)}
                    </button>{" "}
                    {s.confidence < 0.55 && <small>Uncertain transcript</small>}
                    <div>{highlight(s.text, flags)}</div>
                    {flags.map((f) => (
                      <p key={f.id}>
                        <b>{f.kind}</b> · {f.explanation}
                      </p>
                    ))}
                  </section>
                );
              })}
            </div>
          </article>
          <article className="stack">
            <h2>Speech analysis</h2>
            <p>{m.quality_metadata.quality} recording · RMS energy over time</p>
            <ResponsiveContainer width="100%" height={95}>
              <AreaChart
                data={m.additional_features.energy.map((energy, i) => ({
                  energy,
                  time: clock(
                    (i * d.duration) / m.additional_features.energy.length,
                  ),
                }))}
              >
                <Area
                  isAnimationActive={false}
                  dataKey="energy"
                  stroke="#116d66"
                  fill="#a6e8d1"
                />
                <Tooltip
                  labelFormatter={(i) =>
                    clock(
                      (Number(i) * d.duration) /
                        m.additional_features.energy.length,
                    )
                  }
                />
              </AreaChart>
            </ResponsiveContainer>
            {Object.entries(metrics)
              .filter(([k]) => k !== "energy")
              .map(([k, v], i) =>
                i < 5 ? (
                  <div key={k} className="between">
                    {k}
                    <b>{typeof v === "number" ? Number(v.toFixed(3)) : "—"}</b>
                  </div>
                ) : null,
              )}
            <details>
              <summary>All acoustic features</summary>
              {Object.entries(metrics)
                .slice(5)
                .map(
                  ([k, v]) =>
                    k !== "energy" && (
                      <p key={k}>
                        {k} · {v ?? "Unavailable"}
                      </p>
                    ),
                )}
              <p>MFCC means · {m.mfcc_features.join(", ")}</p>
            </details>
            <div className="notice Moderate">
              <b>Interpret with caution</b>
              <p>
                Speech patterns vary with accent, stress, background noise and
                microphone quality. They add no risk points.
              </p>
            </div>
          </article>
        </div>
        <article className="stack">
          <div className="between">
            <h2>What should you do next?</h2>
            <Go to="/history" secondary>
              Back to history
            </Go>
          </div>
          <div className="grid3">
            {r.recommendations.map((t, i) => (
              <section key={t}>
                <small>0{i + 1}</small>
                {t}
              </section>
            ))}
          </div>
        </article>
        <div className="row">
          <Button
            onClick={async () => {
              try {
                const { data } = await api.get("/reports/" + id + "/download", {
                  responseType: "blob",
                });
                const a = document.createElement("a");
                a.href = URL.createObjectURL(data);
                a.download = "CallSentry.pdf";
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 10000);
              } catch (e) {
                set(error(e));
              }
            }}
          >
            Download PDF
          </Button>
          <Button
            variant="secondary"
            disabled={!d.expires}
            onClick={async () => {
              try {
                await api.post("/reports/" + id + "/save");
                reload();
                set("Report saved.");
              } catch (e) {
                set(error(e));
              }
            }}
          >
            {d.expires ? "Save report" : "Saved in history"}
          </Button>
          <Go to="/dashboard" secondary>
            Overview
          </Go>
          <Button
            variant="danger"
            onClick={async () => {
              if (confirm("Permanently delete this report and its recording?"))
                try {
                  await api.delete("/reports/" + id);
                  nav("/history");
                } catch (e) {
                  set(error(e));
                }
            }}
          >
            Delete report
          </Button>
        </div>
      </div>
    </>
  );
}
