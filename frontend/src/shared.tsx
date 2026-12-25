import {
  useEffect,
  useState,
  type ReactNode,
  type ComponentProps,
} from "react";
import { Link } from "react-router-dom";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { Eye, EyeOff } from "lucide-react";
import axios from "axios";
export const api = axios.create({
  baseURL: "/api",
  headers: { "X-CallSentry": "1" },
});
api.interceptors.response.use(
  (r) => r,
  async (e) => {
    const c = e.config;
    if (
      e.response?.status === 401 &&
      !c.url.startsWith("/auth") &&
      !c.retried
    ) {
      c.retried = true;
      try {
        await api.post("/auth/refresh");
      } catch {
        if (c.url != "/users/me") location.assign("/login");
        throw e;
      }
      return api(c);
    }
    throw e;
  },
);
export const error = (e: unknown) =>
  axios.isAxiosError(e)
    ? e.response?.data?.detail ||
      "Unable to reach the service. Please try again."
    : String(e);
export type User = { id: string; full_name: string; email: string };
export type Prefs = {
  notifications: boolean;
  retain_audio: boolean;
  retain_reports: boolean;
};
export type Entry = {
  id: string;
  file_name: string;
  description: string;
  created_at: string;
  duration: number;
  status: string;
  risk_score: number | null;
  risk_level: string;
};
export type Config = {
  max_bytes: number;
  max_seconds: number;
  stages: string[];
  external_ai: boolean;
};
export function useData<T>(url: string) {
  const [data, set] = useState<T>(),
    [err, fail] = useState(""),
    [total, setTotal] = useState(0),
    [version, refresh] = useState(0);
  useEffect(() => {
    let live = true;
    fail("");
    api
      .get(url)
      .then((r) => {
        if (live) {
          setTotal(Number(r.headers["x-total-count"] || 0));
          set(r.data);
        }
      })
      .catch((e) => {
        if (live) fail(error(e));
      });
    return () => {
      live = false;
    };
  }, [url, version]);
  return { data, err, total, reload: () => refresh((v) => v + 1) };
}
export function Loading({ err }: { err?: string }) {
  return err ? (
    <p role="alert">{err}</p>
  ) : (
    <div className="skeleton" aria-label="Loading" role="status" />
  );
}
export function Logo() {
  return (
    <Link className="logo" to="/">
      CallSentry<small>AI CALL INTELLIGENCE</small>
    </Link>
  );
}
const variants = cva("btn", {
  variants: {
    variant: { primary: "primary", secondary: "secondary", danger: "danger" },
  },
  defaultVariants: { variant: "primary" },
});
export function Button({
  asChild,
  variant,
  ...props
}: ComponentProps<"button"> & {
  asChild?: boolean;
  variant?: "primary" | "secondary" | "danger";
}) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={variants({ variant })} {...props} />;
}
export function Go({
  to,
  children,
  secondary = false,
}: {
  to: string;
  children: ReactNode;
  secondary?: boolean;
}) {
  return (
    <Button asChild variant={secondary ? "secondary" : "primary"}>
      <Link to={to}>{children}</Link>
    </Button>
  );
}
export function Head({
  title,
  sub,
  children,
}: {
  title: string;
  sub?: string;
  children?: ReactNode;
}) {
  return (
    <div className="between head">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      {children}
    </div>
  );
}
export function Badge({ level }: { level: string }) {
  return (
    <span className={"badge " + level}>
      {level}
      {["Low", "Moderate", "High"].includes(level) ? " risk" : ""}
    </span>
  );
}
export function Password({
  label = "Password",
  name = "password",
  min = 10,
}: {
  label?: string;
  name?: string;
  min?: number;
}) {
  const [visible, toggle] = useState(false);
  return (
    <label>
      {label}
      <span className="password">
        <input
          name={name}
          type={visible ? "text" : "password"}
          minLength={min}
          required
          maxLength={128}
          placeholder={min === 10 ? "At least 10 characters" : "Enter password"}
        />
        <button
          aria-label={visible ? "Hide password" : "Show password"}
          type="button"
          onClick={() => toggle(!visible)}
        >
          {visible ? <EyeOff /> : <Eye />}
        </button>
      </span>
    </label>
  );
}
export const clock = (s: number) =>
  [Math.floor(s / 60), Math.floor(s % 60)]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");

export function GoogleButton({
  destination,
}: {
  destination: "dashboard" | "upload" | "settings";
}) {
  const { data } = useData<{ enabled: boolean }>("/auth/google/config");
  const [busy, setBusy] = useState(false),
    [err, fail] = useState("");
  const linking = destination === "settings";
  const status = new URLSearchParams(location.search).get("google");
  async function start() {
    setBusy(true);
    try {
      const r = await api.post("/auth/google/start", null, {
        params: { destination },
      });
      location.assign(r.data.url);
    } catch (e) {
      setBusy(false);
      fail(error(e));
    }
  }
  if (!data?.enabled) return null;
  return (
    <>
      <Button type="button" variant="secondary" disabled={busy} onClick={start}>
        {busy
          ? "Opening Google…"
          : linking
            ? "Link Google account"
            : "Continue with Google"}
      </Button>
      {status === "existing" && !linking && (
        <p role="alert">
          This email already has a CallSentry account. Sign in with your
          password, then link Google in Privacy & settings.
        </p>
      )}
      {status === "linked" && linking && (
        <p role="status">
          Google account linked. You can now sign in with Google.
        </p>
      )}
      {(err || status === "failed") && (
        <p role="alert">
          {err ||
            (linking
              ? "Could not link Google. Select the Google account with your CallSentry email."
              : "Google sign-in didn’t finish. Please try again.")}
        </p>
      )}
    </>
  );
}
