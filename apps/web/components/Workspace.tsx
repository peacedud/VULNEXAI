"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Folder,
  History as HistoryIcon,
  Layers3,
  FileText,
  BookOpen,
  Settings as Gear,
  Shield,
  LogOut,
  Menu,
  X,
  LibraryBig,
} from "lucide-react";
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  Tooltip,
  Cell,
} from "recharts";
import { send, Logo, Theme, date } from "./shared";
import { Status, useAction, useResource } from "./resource";
import {
  NewAnalysis,
  History,
  Live,
  ScanRows,
  Heading,
  Start,
  levels,
} from "./Analysis";
import { Findings, Detail } from "./Findings";
import { Reports, Report } from "./Reports";
import { Settings, Projects, Admin } from "./Manage";
import { Programs } from "./Public";

function Chart({
  data,
  severity = false,
}: {
  data: any[];
  severity?: boolean;
}) {
  return (
    <ResponsiveContainer height={170} width="100%">
      <BarChart data={data} margin={{ left: 4, right: 4, top: 14 }}>
        <XAxis
          dataKey="date"
          tick={{ fontSize: 11, fill: "var(--muted)" }}
          tickLine={false}
        />
        <Tooltip
          cursor={false}
          contentStyle={{
            background: "var(--surface)",
            borderRadius: 0,
            color: "var(--ink)",
          }}
        />
        <Bar
          dataKey="items"
          fill="var(--ink)"
          maxBarSize={50}
          isAnimationActive={false}
        >
          {data.map((x, i) => (
            <Cell
              key={i}
              fill={severity && i === 0 ? "var(--red)" : "var(--ink)"}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
function Dashboard() {
  const usage = useResource("usage", 15000),
    recent = useResource("scans?limit=5", 15000),
    u = usage.data;
  const sum = (v: Record<string, number>) =>
    Object.values(v).reduce((a, b) => a + b, 0);
  return (
    <>
      <Heading title="Dashboard" kicker="Workspace">
        <Start />
      </Heading>
      <Status state={usage} />
      {u && (
        <>
          <div className="stats dashboard">
            {[
              [sum(u.statuses), "Total scans"],
              [(u.statuses.Running || 0) + (u.statuses.Queued || 0), "Active"],
              [u.statuses.Completed || 0, "Completed"],
              [u.statuses.Failed || 0, "Failed"],
              [sum(u.severity), "Findings"],
              [u.states["Verified in Controlled Environment"] || 0, "Verified"],
            ].map(([n, label]) => (
              <div key={label}>
                <p>{label}</p>
                <b>{n}</b>
              </div>
            ))}
          </div>
          <div className="formgrid my-5">
            <div className="panel">
              <h3>Severity distribution</h3>
              {sum(u.severity) > 0 ? (
                <Chart
                  severity
                  data={levels.map((s) => ({
                    date: s,
                    items: u.severity[s] || 0,
                  }))}
                />
              ) : (
                <div className="bars">
                  {levels.map((s) => (
                    <div key={s} className="row">
                      <span>{s}</span>
                      <span>{u.severity[s] || 0}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="panel">
              <h3>Findings over time</h3>
              {u.trend.length ? (
                <Chart data={u.trend} />
              ) : (
                <p className="chartempty">
                  A timeline will appear after your first findings.
                </p>
              )}
            </div>
          </div>
          <div className="row my-6">
            <h3>Recent analyses</h3>
            <Link className="textlink" href="/app/history">
              View history →
            </Link>
          </div>
          <Status state={recent} />
          {recent.data && <ScanRows items={recent.data.items} />}
          <div className="panel mt-5 stack">
            <h3>Usage</h3>
            <p>
              {sum(u.ai)} AI requests · {u.tokens ?? "No"} recorded tokens ·{" "}
              {u.statuses.Partial || 0} partial scans ·{" "}
              {u.statuses.Cancelled || 0} cancelled
            </p>
            {u.notifications.map((n: any) => (
              <Link
                className="textlink"
                key={n.id}
                href={"/app/scans/" + n.scan_id}
              >
                {date(n.created_at)} · {n.message}
              </Link>
            ))}
          </div>
        </>
      )}
    </>
  );
}
const links = [
  ["", "Dashboard", LayoutDashboard],
  ["projects", "Projects", Folder],
  ["history", "Scan history", HistoryIcon],
  ["findings", "Findings", Layers3],
  ["reports", "Reports", FileText],
  ["programs", "Programs", LibraryBig],
  ["settings", "Settings", Gear],
] as const;
export default function Workspace({ path }: { path: string }) {
  const [menu, toggle] = useState(false);
  const me = useResource("me"),
    router = useRouter(),
    act = useAction();
  useEffect(() => {
    if ((me.error as any)?.status === 401) {
      localStorage.removeItem("signed");
      router.replace(
        "/login?next=" + encodeURIComponent(path + location.search),
      );
    }
  }, [me.error]);
  const user = me.data;
  if (!user)
    return (
      <main className="wrap py-16">
        <Logo />
        <div className="mt-12">
          <Status state={me} />
        </div>
      </main>
    );
  const [, _, section, id] = path.split("/");
  let page;
  switch (section) {
    case "new":
      page = <NewAnalysis user={user} />;
      break;
    case "scans":
      page = <Live id={id} />;
      break;
    case "history":
      page = <History />;
      break;
    case "projects":
      page = <Projects />;
      break;
    case "findings":
      page = id ? <Detail id={id} /> : <Findings />;
      break;
    case "reports":
      page = id ? <Report id={id} /> : <Reports />;
      break;
    case "settings":
      page = <Settings user={user} reload={me.reload} />;
      break;
    case "admin":
      page = user.admin ? (
        <Admin />
      ) : (
        <p role="alert">Administrator access required.</p>
      );
      break;
    case "programs":
      page = <Programs inside />;
      break;
    default:
      page = <Dashboard />;
  }
  return (
    <div className="workspace">
      <header>
        <Logo />
        <div className="flex gap-3 items-center">
          <Theme />
          <button
            aria-label="Workspace menu"
            className="mob icon"
            onClick={() => toggle(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      <aside className={"side " + (menu ? "show" : "")}>
        <Logo />
        <div className="stack">
          {links.map(([href, title, Icon]) => (
            <Link
              key={title}
              href={href ? "/app/" + href : "/app"}
              className={(section || "") === href ? "current" : ""}
            >
              <Icon size={18} />
              {title}
            </Link>
          ))}
          {user.admin && (
            <Link href="/app/admin">
              <Shield size={18} />
              Administration
            </Link>
          )}
          <Link href="/docs">
            <BookOpen size={18} />
            Documentation
          </Link>
        </div>
        <div className="account">
          <div className="row">
            <strong>{user.name}</strong>
            <Theme />
          </div>
          <small>{user.email}</small>
          <button
            className="textlink mt-5"
            onClick={() =>
              act.run(async () => {
                await send("auth/logout");
                localStorage.removeItem("signed");
                location.assign("/");
              })
            }
          >
            <LogOut size={16} />
            Sign out
          </button>
          {act.error}
        </div>
      </aside>
      <main>{page}</main>
    </div>
  );
}
