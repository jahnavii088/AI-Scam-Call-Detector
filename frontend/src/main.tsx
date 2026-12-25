import { lazy, Suspense, useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Navigate,
  Outlet,
  useLocation,
} from "react-router-dom";
import {
  api,
  error,
  Logo,
  Loading,
  Head,
  Button,
  GoogleButton,
  Password,
  useData,
  type User,
  type Prefs,
} from "./shared";
import { Auth, Landing } from "./Public";
const Dashboard = lazy(() =>
  import("./Dashboard").then((m) => ({ default: m.Dashboard })),
);
const History = lazy(() =>
  import("./Dashboard").then((m) => ({ default: m.History })),
);
const Upload = lazy(() =>
  import("./Audio").then((m) => ({ default: m.Upload })),
);
const Processing = lazy(() =>
  import("./Audio").then((m) => ({ default: m.Processing })),
);
const Report = lazy(() =>
  import("./Report").then((m) => ({ default: m.Report })),
);
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "./style.css";
function Settings({
  user,
  update,
}: {
  user: User;
  update: (user: User) => void;
}) {
  const { data, err } = useData<Prefs>("/settings"),
    [msg, set] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>, kind: string) {
    e.preventDefault();
    const form = e.currentTarget,
      d = new FormData(form);
    if (kind === "password" && d.get("password") !== d.get("confirm"))
      return set("Passwords do not match.");
    try {
      if (kind === "privacy")
        await api.patch(
          "/settings",
          Object.fromEntries(
            ["notifications", "retain_audio", "retain_reports"].map((k) => [
              k,
              d.has(k),
            ]),
          ),
        );
      else {
        d.delete("confirm");
        update((await api.patch("/users/me", Object.fromEntries(d))).data);
        if (kind === "password") form.reset();
      }
      set("Changes saved.");
    } catch (e) {
      set(error(e));
    }
  }
  if (!data) return <Loading err={err} />;
  return (
    <>
      <Head
        title="Privacy & settings"
        sub="Manage your profile, recordings and reports."
      />
      {msg && (
        <p className="notice" role="status">
          {msg}
        </p>
      )}
      <div className="split">
        <div className="stack">
          <article>
            <form onSubmit={(e) => submit(e, "profile")}>
              <h2>Your profile</h2>
              <label>
                Full name
                <input
                  name="full_name"
                  defaultValue={user.full_name}
                  maxLength={80}
                  required
                />
              </label>
              <p>{user.email}</p>
              <Button>Save profile</Button>
              <GoogleButton destination="settings" />
            </form>
          </article>
          <article>
            <form onSubmit={(e) => submit(e, "privacy")}>
              <h2>Privacy preferences</h2>
              {(
                ["retain_audio", "retain_reports", "notifications"] as const
              ).map((k, i) => (
                <label className="check" key={k}>
                  <input name={k} type="checkbox" defaultChecked={data[k]} />
                  {
                    [
                      "Keep audio for seven days for report playback",
                      "Save reports and transcripts in history",
                      "Show in-app completion notices",
                    ][i]
                  }
                </label>
              ))}
              <p>
                Applies to future analyses. Otherwise audio is deleted after
                analysis and unsaved reports expire after one hour. Temporary
                uploads expire after one hour.
              </p>
              <Button>Save preferences</Button>
            </form>
          </article>
        </div>
        <div className="stack">
          <article>
            <form onSubmit={(e) => submit(e, "password")}>
              <h2>Change password</h2>
              <Password
                name="current_password"
                label="Current password"
                min={1}
              />
              <Password label="New password" />
              <Password name="confirm" label="Confirm password" />
              <Button>Change password</Button>
            </form>
          </article>
          <article className="stack">
            <h2>Permanent deletion</h2>
            <p>
              Deleting history also removes associated recordings. This cannot
              be undone.
            </p>
            {["audio", "reports", "users/me"].map((path, i) => {
              const title = [
                "Delete stored recordings",
                "Delete analysis history",
                "Delete account",
              ][i];
              return (
                <Button
                  key={path}
                  variant="danger"
                  onClick={async () => {
                    if (confirm(title + " permanently?"))
                      try {
                        await api.delete("/" + path);
                        if (i === 2) location.replace("/");
                        else set("Deletion complete.");
                      } catch (e) {
                        set(error(e));
                      }
                  }}
                >
                  {title}
                </Button>
              );
            })}
          </article>
        </div>
      </div>
    </>
  );
}
function App() {
  const [user, set] = useState<User | null>(),
    [err, fail] = useState(""),
    { pathname } = useLocation();
  useEffect(() => {
    api
      .get("/users/me")
      .then((r) => set(r.data))
      .catch((e) => {
        if (e.response?.status !== 401) fail(error(e));
        set(null);
      });
  }, []);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  if (user === undefined) return <Loading />;
  return (
    <Routes>
      <Route path="/" element={<Landing user={user} />} />
      {["login", "register", "forgot-password", "reset-password"].map(
        (mode) => (
          <Route
            key={mode}
            path={mode === "reset-password" ? "/reset" : "/" + mode}
            element={<Auth key={mode} mode={mode} onUser={set} />}
          />
        ),
      )}
      <Route
        element={
          !user ? (
            <Navigate replace to={"/login?next=" + pathname} />
          ) : (
            <div className="shell">
              <aside>
                <Logo />
                <small>WORKSPACE</small>
                <nav>
                  {[
                    ["/dashboard", "Overview"],
                    ["/upload", "Analyze a call"],
                    ["/history", "Analysis history"],
                    ["/settings", "Privacy & settings"],
                  ].map(([to, t]) => (
                    <NavLink
                      className={({ isActive }) =>
                        isActive ||
                        (to === "/history" &&
                          pathname.startsWith("/reports/")) ||
                        (to === "/upload" &&
                          pathname.startsWith("/processing/"))
                          ? "active"
                          : ""
                      }
                      key={to}
                      to={to}
                    >
                      {t}
                    </NavLink>
                  ))}
                </nav>
                <div className="inset">
                  <b>Stay in control</b>
                  <p>
                    Never share passwords or verification codes. Verify
                    unexpected requests independently.
                  </p>
                </div>
                <button
                  onClick={async () => {
                    try {
                      await api.post("/auth/logout");
                      location.replace("/");
                    } catch (e) {
                      fail(error(e));
                    }
                  }}
                >
                  Sign out
                </button>
              </aside>
              <main>
                <header className="between">
                  <small>CALL ANALYSIS WORKSPACE</small>
                  <NavLink to="/settings">
                    <b>{user.full_name[0].toUpperCase()}</b>
                    {user.full_name}
                  </NavLink>
                </header>
                {err && <p role="alert">{err}</p>}
                <Suspense fallback={<Loading />}>
                  <Outlet />
                </Suspense>
              </main>
            </div>
          )
        }
      >
        <Route path="/dashboard" element={user && <Dashboard user={user} />} />
        <Route
          path="/settings"
          element={user && <Settings user={user} update={set} />}
        />
        <Route path="/upload" element={<Upload />} />
        <Route path="/history" element={<History />} />
        <Route path="/processing/:id" element={<Processing />} />
        <Route path="/reports/:id" element={<Report />} />
      </Route>
      <Route path="*" element={<Navigate replace to="/" />} />
    </Routes>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
