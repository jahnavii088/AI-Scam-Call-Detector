import { useState, useEffect } from "react";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { Trash2 } from "lucide-react";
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
  type User,
} from "./shared";
const levels = ["High", "Moderate", "Low", "Inconclusive"];
function Rows({ rows, reload }: { rows: Entry[]; reload?: () => void }) {
  const [err, fail] = useState("");
  if (!rows.length)
    return (
      <article>
        <p>No matching analyses. Upload a recording or change your filters.</p>
      </article>
    );
  return (
    <article className="tablewrap">
      {err && <p role="alert">{err}</p>}
      <table>
        <thead>
          <tr>
            {[
              "Recording",
              "Date",
              "Duration",
              "Risk result",
              "Score",
              "Report",
              "",
            ].map((t) => (
              <th key={t}>{t}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <b>{r.file_name}</b>
                <p>{r.description}</p>
              </td>
              <td>{new Date(r.created_at + "Z").toLocaleString()}</td>
              <td>{clock(r.duration)}</td>
              <td>
                <Badge level={r.risk_level || r.status} />
              </td>
              <td>{r.risk_score == null ? "—" : r.risk_score + "/100"}</td>
              <td>
                {r.status === "Complete" ? (
                  <Go secondary to={"/reports/" + r.id}>
                    View report
                  </Go>
                ) : (
                  <Go secondary to={"/processing/" + r.id}>
                    View status
                  </Go>
                )}
              </td>
              <td>
                {reload && (
                  <button
                    aria-label={"Delete " + r.file_name}
                    onClick={async () => {
                      if (
                        confirm(
                          "Delete this analysis and recording permanently?",
                        )
                      )
                        try {
                          await api.delete("/analysis/" + r.id);
                          reload();
                        } catch (e) {
                          fail(error(e));
                        }
                    }}
                  >
                    <Trash2 />
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  );
}
const newButton = <Go to="/upload">+ New analysis</Go>;
export function Dashboard({ user }: { user: User }) {
  const { data, err } = useData<{
      total: number;
      distribution: Record<string, number>;
      activity: Record<string, number>;
    }>("/dashboard/statistics"),
    recent = useData<Entry[]>("/dashboard/recent");
  if (!data || !recent.data) return <Loading err={err || recent.err} />;
  const days = Array.from({ length: 7 }, (_, i) => {
    let date = new Date(Date.now() - (6 - i) * 86400000)
      .toISOString()
      .slice(0, 10);
    return { date: date.slice(5), calls: data.activity[date] || 0 };
  });
  return (
    <>
      <Head
        title="Overview"
        sub={
          "Welcome back, " +
          user.full_name +
          ". Here is your recent analysis activity."
        }
      >
        {newButton}
      </Head>
      <div className="stack">
        <div className="stats">
          {["Calls analyzed", "High", "Moderate", "Low"].map((k, i) => (
            <article key={k}>
              <small>{i ? k + " risk" : k}</small>
              <strong className={k}>
                {i ? data.distribution[k] || 0 : data.total}
              </strong>
              <p>
                {
                  [
                    "Completed analyses",
                    "Review flagged calls",
                    "Check supporting evidence",
                    "No strong indicators found",
                  ][i]
                }
              </p>
            </article>
          ))}
        </div>
        <div className="split">
          <article className="stack">
            <h2>Analyze a recording</h2>
            <p>
              Upload audio to review speech content, acoustic patterns and
              potential scam indicators.
            </p>
            <div className="mint stack">
              <small>MP3, WAV, M4A</small>
              <h3>Start with an audio file</h3>
              <p>Recordings should be shared only with permission.</p>
              <Go to="/upload">Upload audio</Go>
            </div>
          </article>
          <article className="stack">
            <h2>Risk distribution</h2>
            {levels.map((k) => (
              <div key={k} className={k}>
                <div className="between">
                  {k}
                  <b>{data.distribution[k] || 0}</b>
                </div>
                <div className="meter">
                  <i
                    style={{
                      width:
                        (100 * (data.distribution[k] || 0)) /
                          (data.total || 1) +
                        "%",
                    }}
                  />
                </div>
              </div>
            ))}
          </article>
        </div>
        <div className="between">
          <h2>Recent analyses</h2>
          <Go to="/history" secondary>
            View all
          </Go>
        </div>
        <Rows rows={recent.data} />
        <article>
          <h2>Analysis activity · past week (UTC)</h2>
          <ResponsiveContainer width="100%" height={165}>
            <BarChart data={days}>
              <XAxis dataKey="date" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="calls" fill="#116d66" radius={[5, 5, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </article>
      </div>
    </>
  );
}
export function History() {
  const [q, search] = useState(""),
    [level, filter] = useState(""),
    [date, onDate] = useState(""),
    [sort, order] = useState("Newest"),
    [page, go] = useState(0);
  const params = new URLSearchParams({
    q,
    page: String(page + 1),
    limit: "8",
    sort: sort === "Highest score" ? "score" : sort.toLowerCase(),
  });
  if (level) params.set("risk_level", level.toLowerCase());
  if (date) params.set("date", date);
  const { data, err, reload, total } = useData<Entry[]>("/reports?" + params);
  const last = Math.max(0, Math.ceil(total / 8) - 1),
    p = Math.min(page, last);
  useEffect(() => {
    if (page > last) go(last);
  }, [page, last]);
  if (!data || err) return <Loading err={err} />;
  return (
    <>
      <Head
        title="Analysis history"
        sub="Review saved reports and monitor pending analyses."
      >
        {newButton}
      </Head>
      <div className="stack">
        <div className="filters" onChange={() => go(0)}>
          <label>
            Search
            <input
              type="search"
              placeholder="Recording or description"
              value={q}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <label>
            Risk level
            <select value={level} onChange={(e) => filter(e.target.value)}>
              <option value="">All levels</option>
              {levels.map((l) => (
                <option key={l}>{l}</option>
              ))}
            </select>
          </label>
          <label>
            Date (UTC)
            <input
              type="date"
              value={date}
              onChange={(e) => onDate(e.target.value)}
            />
          </label>
          <label>
            Sort by
            <select value={sort} onChange={(e) => order(e.target.value)}>
              <option>Newest</option>
              <option>Oldest</option>
              <option>Highest score</option>
            </select>
          </label>
        </div>
        <Rows rows={data} reload={reload} />
        <div className="between">
          <Button variant="secondary" disabled={!p} onClick={() => go(p - 1)}>
            Previous
          </Button>
          {p + 1} / {last + 1}
          <Button
            variant="secondary"
            disabled={p === last}
            onClick={() => go(p + 1)}
          >
            Next
          </Button>
        </div>
      </div>
    </>
  );
}
