import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  api,
  error,
  Go,
  Logo,
  Badge,
  Button,
  GoogleButton,
  Password,
  type User,
} from "./shared";
import sample from "./wave100.json";
import plain from "./wave235.json";
function Wave({ neutral = false }) {
  return (
    <div className="wave" aria-hidden>
      {(neutral ? plain : sample).map((n, i) => (
        <i
          key={i}
          style={{
            height: Math.abs(n) / (neutral ? 1.38 : 1.18) + "%",
            background: n < 0 ? "#a63131" : "#116d66",
          }}
        />
      ))}
    </div>
  );
}
export function Landing({ user }: { user?: User | null }) {
  return (
    <div className="landing">
      <header className="between">
        <Logo />
        <nav>
          {!user && (
            <>
              <Link to="/register">Sign up</Link>
              <Go to="/login" secondary>
                Sign in
              </Go>
            </>
          )}
          {user && (
            <Go to="/dashboard" secondary>
              Overview
            </Go>
          )}
          <Go to="/upload">Analyze a call</Go>
        </nav>
      </header>
      <main className="hero">
        <section>
          <small>SPEECH + CONTENT ANALYSIS</small>
          <h1>
            Hear beyond
            <br />
            the words.
          </h1>
          <p>
            Understand whether a suspicious call contains potential scam
            indicators, with a clear AI-assisted report you can actually use.
          </p>
          <Go to="/upload">Analyze a recording</Go>
          <small>
            No live call monitoring • Upload recordings you have permission to
            analyze.
          </small>
        </section>
        <article className="sample">
          <small>SAMPLE ANALYSIS</small>
          <div className="between">
            <div>
              <strong>87 / 100</strong>
              <h3>High risk indicators</h3>
            </div>
            <Badge level="High" />
          </div>
          <Wave />
          <div className="inset">
            <h3>Suspicious request detected</h3>
            <p>
              The conversation includes pressure to act quickly and requests for
              sensitive information.
            </p>
          </div>
          <small>Illustrative score, not a verified outcome</small>
        </article>
      </main>
      <section aria-label="How it works" className="grid3">
        {[
          [
            "Upload",
            "Provide an audio recording you have permission to analyze.",
          ],
          [
            "Analyze",
            "AI evaluates speech, transcript, and potential warning signs.",
          ],
          [
            "Understand",
            "Review the risk level, evidence, limitations and next steps.",
          ],
        ].map(([t, p], i) => (
          <article key={t}>
            <small>0{i + 1}</small>
            <h2>{t}</h2>
            <p>{p}</p>
          </article>
        ))}
      </section>
      <footer>
        CallSentry is an educational prototype, not a fraud verification
        service.
      </footer>
      <article className="faq">
        <h2>Privacy & frequently asked questions</h2>
        {[
          [
            "What happens to my audio?",
            "Recordings are deleted after successful analysis by default. Temporary uploads expire after an hour. Manage saved reports and optional audio retention in settings.",
          ],
          [
            "What does the score mean?",
            "The score adds points for distinct indicators, such as requests for codes or urgent payments. Review the timestamped evidence before drawing conclusions.",
          ],
          [
            "Which languages are supported?",
            "Scoring is currently available in English. Hindi and Telugu transcription are experimental.",
          ],
        ].map(([q, a]) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </article>
    </div>
  );
}
export function Auth({
  mode,
  onUser,
}: {
  mode: string;
  onUser: (u: User) => void;
}) {
  const nav = useNavigate(),
    [params] = useSearchParams(),
    [err, fail] = useState(""),
    [busy, set] = useState(false),
    [sent, done] = useState(false);
  const reg = mode === "register",
    forgot = mode === "forgot-password",
    reset = mode === "reset-password",
    login = mode === "login";
  const next = params.get("next") === "/upload" ? "/upload" : "/dashboard";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.currentTarget));
    if ((reg || reset) && d.password !== d.confirm)
      return fail("Passwords do not match.");
    delete d.confirm;
    if (reset) d.token = location.hash.slice(1);
    set(true);
    fail("");
    try {
      const r = await api.post("/auth/" + mode, d);
      if (forgot || reset) done(true);
      else {
        onUser(r.data);
        nav(next, { replace: true });
      }
    } catch (e) {
      fail(error(e));
    } finally {
      set(false);
    }
  }
  return (
    <main className="auth">
      <section>
        <Logo />
        <div>
          <h1>Confidence starts with context.</h1>
          <p>
            Analyze recordings, understand why something feels suspicious, and
            decide what to do next.
          </p>
          <Wave neutral />
          <small>Your recordings deserve careful handling.</small>
        </div>
      </section>
      <article>
        <h1>
          {reg
            ? "Create account"
            : login
              ? "Welcome back"
              : forgot
                ? "Forgot password?"
                : "Reset password"}
        </h1>
        {sent ? (
          <p role="status">
            {forgot
              ? "If the email is registered, check your inbox for a reset link."
              : "Password updated. Sign in with your new password."}
          </p>
        ) : (
          <form onSubmit={submit}>
            <p>
              {login
                ? "Sign in to review your call analyses."
                : reg
                  ? "Create a private workspace for your calls."
                  : forgot
                    ? "Enter the email address for your account."
                    : "Choose a new password."}
            </p>
            {(reg || login) && (
              <GoogleButton
                destination={next === "/upload" ? "upload" : "dashboard"}
              />
            )}
            {reg && (
              <label>
                Full name
                <input name="full_name" required maxLength={80} />
              </label>
            )}
            {!reset && (
              <label>
                Email address
                <input
                  name="email"
                  type="email"
                  required
                  placeholder="you@example.com"
                />
              </label>
            )}
            {!forgot && <Password min={login ? 1 : 10} />}
            {(reg || reset) && (
              <Password name="confirm" label="Confirm password" />
            )}
            {err && <p role="alert">{err}</p>}
            <Button disabled={busy}>
              {busy
                ? "Please wait…"
                : login
                  ? "Sign in"
                  : reg
                    ? "Sign up"
                    : forgot
                      ? "Send reset link"
                      : "Change password"}
            </Button>
            {login && <Link to="/forgot-password">Forgot password?</Link>}
          </form>
        )}
        <hr />
        <Link to={login ? "/register?next=" + next : "/login?next=" + next}>
          {login ? "New here? Create an account" : "Back to sign in"}
        </Link>
        <Link to="/">Back to home</Link>
      </article>
    </main>
  );
}
