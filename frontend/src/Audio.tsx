import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import WaveSurfer from "wavesurfer.js";
import { Pause, Play, UploadCloud, Check, Circle, Loader } from "lucide-react";
import {
  api,
  error,
  Head,
  Loading,
  Button,
  Go,
  useData,
  clock,
  type Config,
  type Prefs,
} from "./shared";

export function Player({
  source,
  seek,
  onDuration,
}: {
  source: File | string;
  seek?: { time: number };
  onDuration?: (duration: number) => void;
}) {
  const el = useRef<HTMLDivElement>(null),
    ref = useRef<WaveSurfer | null>(null);
  const [playing, set] = useState(false),
    [duration, ready] = useState(0),
    [time, tick] = useState(0),
    [err, fail] = useState("");
  useEffect(() => {
    const w = WaveSurfer.create({
      container: el.current!,
      height: 88,
      waveColor: "#116d66",
      progressColor: "#102936",
      barWidth: 3,
      barGap: 3,
      barRadius: 2,
      normalize: true,
    });
    ref.current = w;
    w.on("ready", (d) => {
      ready(d);
      onDuration?.(d);
    });
    w.on("error", () =>
      fail("Unable to decode this recording. Please replace the file."),
    );
    w.on("timeupdate", tick);
    w.on("play", () => set(true));
    w.on("pause", () => set(false));
    const url =
      typeof source === "string" ? source : URL.createObjectURL(source);
    w.load(url).catch(() => {
      if (ref.current === w)
        fail(
          "Audio unavailable. Try another file or check retention settings.",
        );
    });
    return () => {
      ref.current = null;
      w.destroy();
      if (typeof source !== "string") URL.revokeObjectURL(url);
    };
  }, [source]);
  useEffect(() => {
    if (seek && duration) {
      ref.current?.setTime(seek.time);
      ref.current?.play().catch(() => fail("Press play to continue."));
    }
  }, [seek, duration]);
  return (
    <div className="player">
      <div ref={el} />
      {err ? (
        <p role="alert">{err}</p>
      ) : (
        <div className="between">
          <button
            aria-label={playing ? "Pause" : "Play"}
            disabled={!duration}
            onClick={() => ref.current?.playPause()}
          >
            {playing ? <Pause /> : <Play />}
          </button>
          <span>
            {clock(time)} / {clock(duration)}
          </span>
          <input
            type="range"
            aria-label="Seek"
            max={duration}
            step=".1"
            value={time}
            onChange={(e) => ref.current?.setTime(+e.target.value)}
          />
          <select
            aria-label="Playback speed"
            defaultValue="1"
            onChange={(e) => ref.current?.setPlaybackRate(+e.target.value)}
          >
            {[0.5, 1, 1.25, 1.5, 2].map((i) => (
              <option key={i} value={i}>
                {i}×
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
}
export function Upload() {
  const { data: c, err } = useData<Config>("/health"),
    prefs = useData<Prefs>("/settings");
  const [file, choose] = useState<File>(),
    [desc, describe] = useState(""),
    [lang, select] = useState("auto"),
    [consent, agree] = useState(false),
    [message, fail] = useState(""),
    [busy, set] = useState(false),
    [duration, ready] = useState(0),
    [progress, update] = useState(0),
    [drag, hover] = useState(false);
  const nav = useNavigate();
  if (!c || !prefs.data) return <Loading err={err || prefs.err} />;
  const max = c.max_bytes / 1048576;
  function pick(f?: File) {
    fail("");
    ready(0);
    if (!f) agree(false);
    choose(undefined);
    if (
      f &&
      (!/\.(mp3|m4a|wav)$/i.test(f.name) || !f.size || f.size > max * 1048576)
    )
      return fail("Choose a nonempty WAV, MP3 or M4A up to " + max + " MB.");
    choose(f);
  }
  async function start() {
    if (!file || !consent) return;
    const d = new FormData();
    d.append("file", file);
    d.append("description", desc);
    d.append("language", lang);
    d.append("consent", "true");
    set(true);
    fail("");
    update(0);
    try {
      const a = await api.post("/audio/upload", d, {
        onUploadProgress: (p) => update(p.progress || 0),
      });
      const job = await api.post("/analysis/start", { audio_id: a.data.id });
      nav("/processing/" + job.data.id, { replace: true });
    } catch (e) {
      fail(error(e));
      set(false);
    }
  }
  if (busy)
    return (
      <article>
        <h2>{progress === 1 ? "Validating recording" : "Uploading audio"}</h2>
        <progress max={1} value={progress} />
        <p>Keep this page open until the upload finishes.</p>
      </article>
    );
  const invalid = duration > c.max_seconds || (duration > 0 && duration < 1);
  return (
    <>
      <Head
        title={file ? "Audio ready" : "Upload recording"}
        sub="Analyze a recorded call for potential scam indicators."
      />
      <div className="split">
        <article className="stack">
          {!file ? (
            <label
              className={"drop " + (drag ? "drag" : "")}
              onDragOver={(e) => {
                e.preventDefault();
                hover(true);
              }}
              onDragLeave={() => hover(false)}
              onDrop={(e) => {
                e.preventDefault();
                hover(false);
                pick(e.dataTransfer.files[0]);
              }}
            >
              <UploadCloud size={42} />
              <h2>Drop your recording here</h2>
              <p>
                MP3, WAV or M4A · Up to {max} MB · {c.max_seconds / 60} min
              </p>
              <span className="btn primary">Browse files</span>
              <input
                className="sr-only"
                type="file"
                accept=".mp3,.wav,.m4a"
                onChange={(e) => pick(e.target.files?.[0])}
              />
            </label>
          ) : (
            <>
              <div className="between">
                <div>
                  <h2>{file.name}</h2>
                  <p>{(file.size / 1048576).toFixed(2)} MB</p>
                </div>
                <button onClick={() => pick()}>Remove or replace</button>
              </div>
              <Player source={file} onDuration={ready} />
            </>
          )}
          {invalid && (
            <p role="alert">
              Choose a recording between 1 and {c.max_seconds} seconds.
            </p>
          )}
          {message && <p role="alert">{message}</p>}
          <label>
            Call description (optional)
            <input
              maxLength={300}
              placeholder="e.g. Unexpected bank call"
              value={desc}
              onChange={(e) => describe(e.target.value)}
            />
          </label>
          <label>
            Conversation language
            <select value={lang} onChange={(e) => select(e.target.value)}>
              <option value="auto">Detect automatically</option>
              <option value="en">English</option>
              <option value="hi">Hindi · transcription only</option>
              <option value="te">Telugu · transcription only</option>
            </select>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => agree(e.target.checked)}
            />
            I have permission to upload and analyze this recording.
          </label>
          <Button
            disabled={!consent || !file || !duration || invalid}
            onClick={start}
          >
            Start AI analysis
          </Button>
        </article>
        <article className="stack">
          <h2>Your privacy</h2>
          <p>Preview stays on this device until you start analysis.</p>
          <p>
            {prefs.data.retain_audio
              ? "Recordings are kept for up to seven days."
              : "Audio is deleted after successful analysis. Keep audio in settings to enable report playback."}
          </p>
          <p>
            {prefs.data.retain_reports
              ? "Reports and transcripts are saved to history."
              : "Reports expire after one hour unless you save them."}
          </p>
          {c.external_ai && (
            <p>
              Signal types and timestamps are shared with OpenAI for
              explanations.
            </p>
          )}
          <Go to="/settings" secondary>
            Privacy & settings
          </Go>
        </article>
      </div>
    </>
  );
}
export function Processing() {
  const { id } = useParams(),
    nav = useNavigate(),
    config = useData<Config>("/health"),
    prefs = useData<Prefs>("/settings");
  const [status, stage] = useState("Queued"),
    [err, fail] = useState(""),
    [attempt, retry] = useState(0);
  useEffect(() => {
    let live = true,
      timer: number;
    async function poll() {
      try {
        const { data } = await api.get("/analysis/" + id + "/status");
        if (!live) return;
        stage(data.status);
        if (data.status === "Complete") {
          nav("/reports/" + id, {
            replace: true,
            state: { notify: prefs.data?.notifications },
          });
          return;
        }
        if (data.error) return fail(data.error);
        timer = window.setTimeout(poll, 1200);
      } catch (e) {
        if (live) fail(error(e));
      }
    }
    poll();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [id, attempt, prefs.data]);
  const steps = config.data?.stages.slice(0, -1);
  if (!steps) return <Loading err={config.err} />;
  const index = steps.indexOf(status);
  return (
    <>
      <Head
        title="Analysis in progress"
        sub="You can leave this page and check progress in history."
      />
      <article className="stack narrow">
        <h2 aria-live="polite">{status}</h2>
        {err ? (
          <>
            <p role="alert">{err}</p>
            <Button
              onClick={async () => {
                try {
                  if (status === "Failed")
                    await api.post("/analysis/" + id + "/retry");
                  fail("");
                  retry(attempt + 1);
                } catch (e) {
                  fail(error(e));
                }
              }}
            >
              Retry
            </Button>
          </>
        ) : (
          <>
            <progress value={index + 1} max={steps.length + 1} />
            {["Uploading audio", ...steps].map((s, i) => (
              <div className="row" key={s}>
                {i <= index ? (
                  <Check />
                ) : i === index + 1 ? (
                  <Loader className="animate-spin" />
                ) : (
                  <Circle />
                )}
                {s}
              </div>
            ))}
          </>
        )}
        <Go to="/history" secondary>
          View history
        </Go>
      </article>
    </>
  );
}
