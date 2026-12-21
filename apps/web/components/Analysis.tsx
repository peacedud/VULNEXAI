"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  FileUp,
  Plus,
  ArrowUpRight,
  Check,
  ShieldCheck,
  Clock,
} from "lucide-react";
import { api, send, modes, short, date } from "./shared";
import { Button } from "./ui/button";
import { useResource, useAction, Status } from "./resource";

export const active = (s: string) => ["Queued", "Running"].includes(s);
export const duration = (s: any) =>
  s.started_at
    ? Math.max(
        0,
        (Date.parse(s.finished_at || new Date().toISOString()) -
          Date.parse(s.started_at)) /
          1000,
      ).toFixed(1) + " s"
    : "—";
export const levels = ["Critical", "High", "Medium", "Low", "Informational"];
export function Heading({
  kicker,
  title,
  children,
}: {
  kicker: string;
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="row head">
      <div>
        <div className="eyebrow">
          <i />
          {kicker}
        </div>
        <h1 className="page-title">
          {title}
          <span className="red">.</span>
        </h1>
      </div>
      {children}
    </div>
  );
}
export function Start() {
  return (
    <Button size="sm" asChild>
      <Link href="/app/new">
        <Plus size={16} />
        New analysis
      </Link>
    </Button>
  );
}
export function Pager({ total, offset, set, size = 20 }: any) {
  return total > size ? (
    <div className="row pager">
      <button disabled={!offset} onClick={() => set(offset - size)}>
        ← Previous
      </button>
      <span>
        {offset + 1}–{Math.min(total, offset + size)} of {total}
      </span>
      <button
        disabled={offset + size >= total}
        onClick={() => set(offset + size)}
      >
        Next →
      </button>
    </div>
  ) : null;
}
export function Empty({
  title,
  body,
  action = false,
}: {
  title: string;
  body: string;
  action?: boolean;
}) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      <p>{body}</p>
      {action && <Start />}
    </div>
  );
}
export function Badge({ value }: { value: string }) {
  return <span className={"badge " + value.split(" ")[0]}>{value}</span>;
}
export function NewAnalysis({ user }: { user: any }) {
  const projects = useResource("projects"),
    programs = useResource("programs"),
    tools = useResource("tools/status"),
    act = useAction();
  const router = useRouter();
  const [mode, select] = useState("File"),
    [file, attach] = useState<File | null>(null),
    [pid, choose] = useState(""),
    [title, name] = useState(""),
    [program, policy] = useState(""),
    [drag, hover] = useState(false);
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const initial = params.get("mode");
    if (modes.some((m) => m.label === initial)) select(initial!);
    choose(params.get("project") || "");
  }, []);
  const web = mode === "Website",
    repo = mode === "Repository";
  const allowed = programs.data?.find((p: any) => p.id === program)?.current;
  function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    act.run(async () => {
      if (!file) throw Error("Select an authorized file first.");
      if (file.size > user.max_upload)
        throw Error("File exceeds the upload limit.");
      let id = pid;
      if (!id) {
        id = (await send("projects", { name: title })).id;
        choose(id);
        projects.reload();
      }
      const metadata = {
        mode,
        project_id: id,
        program_id: program || null,
        target: mode === "File" ? file.name : f.get("target"),
        authorized: f.has("authorized"),
      };
      const body = new FormData();
      body.set("metadata", JSON.stringify(metadata));
      body.set("file", file);
      body.set("description", String(f.get("description") || ""));
      body.set("use_ai", String(f.has("ai")));
      const result = await api("scans", { method: "POST", body });
      router.push("/app/scans/" + result.id);
    });
  }
  return (
    <>
      <Heading kicker="Offline review" title="New analysis" />
      <div className="modegrid">
        {modes.map((m) => (
          <button
            key={m.label}
            aria-pressed={mode === m.label}
            onClick={() => {
              select(m.label);
              attach(null);
              policy("");
            }}
          >
            <m.icon size={23} />
            {m.name}
          </button>
        ))}
      </div>
      <div className="columns">
        <form className="panel stack" key={mode} onSubmit={submit}>
          <h3>
            {web
              ? "Website evidence"
              : repo
                ? "Repository export"
                : "File upload"}
          </h3>
          <Status state={projects} />
          {!!projects.data?.length && (
            <label>
              Project
              <select value={pid} onChange={(e) => choose(e.target.value)}>
                <option value="">Create a new project</option>
                {projects.data.map((p: any) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {!pid && (
            <label>
              Project name
              <input
                required
                maxLength={80}
                value={title}
                onChange={(e) => name(e.target.value)}
                placeholder="Project name"
              />
            </label>
          )}
          {mode !== "File" && (
            <label>
              {mode} URL
              <input
                type="url"
                name="target"
                required
                placeholder={
                  web
                    ? "https://example.org"
                    : "https://github.com/owner/project"
                }
              />
              <small>
                Scope reference only. Attach{" "}
                {web
                  ? "an existing SARIF report"
                  : "a ZIP export or SARIF report"}{" "}
                below. No remote connection is made.
              </small>
            </label>
          )}
          <label
            className={"upload " + (drag ? "over" : "")}
            onDrop={(e) => {
              e.preventDefault();
              hover(false);
              attach(e.dataTransfer.files[0] || null);
            }}
            onDragOver={(e) => {
              e.preventDefault();
              hover(true);
            }}
            onDragLeave={() => hover(false)}
          >
            <FileUp size={27} />
            <strong>{file ? file.name : "Drop a file or browse"}</strong>
            <small>
              {file
                ? (file.size / 1024).toFixed(1) + " KB · Click to replace"
                : (web
                    ? "SARIF 2.1.0"
                    : repo
                      ? "ZIP or SARIF"
                      : "Source, ZIP, manifest, or SARIF") +
                  " · " +
                  user.max_upload / 1048576 +
                  " MB maximum"}
            </small>
            <input
              type="file"
              aria-label="Upload file"
              onChange={(e) => attach(e.target.files?.[0] || null)}
            />
          </label>
          <label>
            Description{" "}
            <textarea
              maxLength={600}
              name="description"
              placeholder="Optional context for the reviewer"
            />
          </label>
          {mode !== "File" && (
            <label>
              Bug bounty program
              <select value={program} onChange={(e) => policy(e.target.value)}>
                <option value="">None · Independent authorization</option>
                {programs.data?.map((p: any) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                    {p.current ? "" : " · Unverified"}
                  </option>
                ))}
              </select>
              {program && !allowed && (
                <span role="alert">
                  No current verified policy. Program review is blocked.
                </span>
              )}
            </label>
          )}
          <Status state={tools} />
          <Status state={programs} />
          <label className="check">
            <input type="checkbox" name="ai" disabled={!tools.data?.ai} />
            <span>
              AI review guidance{" "}
              {tools.data?.ai
                ? "· " + tools.data.provider
                : "· Provider not configured"}
              <small>Only classification and evidence flags are shared.</small>
            </span>
          </label>
          <label className="check">
            <input type="checkbox" required name="authorized" />I am authorized
            to process this material and any associated evidence offline.
          </label>
          {act.error}
          <Button disabled={act.busy || (!!program && !allowed)}>
            {act.busy ? "Submitting…" : "Start analysis"}
            <ArrowRight size={17} />
          </Button>
        </form>
        <aside className="stack">
          <div className="panel stack">
            <ShieldCheck size={26} />
            <h3>Review scope</h3>
            {[
              ...(web ? [] : ["Source inventory", "Dependency declarations"]),
              "Existing SARIF results",
              "Duplicate and location checks",
              "Private report draft",
            ].map((t) => (
              <div key={t} className="inline-flex items-center gap-2">
                <Check size={16} />
                {t}
              </div>
            ))}
            <p>
              No code execution, target requests, or live vulnerability testing.
            </p>
          </div>
          <div className="panel stack">
            <Clock size={22} />
            <strong>Resource limits</strong>
            <p>
              One worker slot · {user.timeout} seconds maximum ·{" "}
              {user.concurrency} concurrent jobs per account.
            </p>
            <Link className="textlink" href="/docs">
              Supported inputs <ArrowUpRight size={16} />
            </Link>
          </div>
        </aside>
      </div>
    </>
  );
}
export function FindingRows({ items }: { items: any[] }) {
  return items.length ? (
    <div className="tableframe">
      <table>
        <thead>
          <tr>
            {[
              "Finding",
              "Severity",
              "Component",
              "CWE",
              "Source",
              "Confidence",
              "Review status",
              "Discovered",
            ].map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((x) => (
            <tr key={x.id}>
              <td>
                <Link href={"/app/findings/" + x.id}>{x.title}</Link>
                <small className="mono">{short(x.id)}</small>
              </td>
              <td>
                <Badge value={x.severity} />
              </td>
              <td>
                {x.component}
                {x.line ? ":" + x.line : ""}
              </td>
              <td>{x.cwe || "—"}</td>
              <td>{x.source}</td>
              <td>{x.confidence}</td>
              <td>{x.state}</td>
              <td>{date(x.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty title="No findings" body="No records match this selection." />
  );
}
export function Live({ id }: { id: string }) {
  const path = "scans/" + id;
  const s = useResource(path),
    findings = useResource(path + "/findings"),
    act = useAction();
  const [events, log] = useState<any[]>([]),
    [trouble, problem] = useState(false),
    [, tock] = useState(0);
  useEffect(() => {
    const stream = new EventSource("/api/v1/" + path + "/events");
    stream.onopen = () => problem(false);
    stream.onmessage = (e) => {
      const row = JSON.parse(e.data);
      log((prev) =>
        prev.some((x) => x.id === row.id) ? prev : [...prev, row],
      );
      s.reload();
    };
    stream.addEventListener("done", () => {
      stream.close();
      s.reload();
      findings.reload();
    });
    stream.onerror = () => problem(true);
    return () => stream.close();
  }, [path]);
  const scan = s.data;
  useEffect(() => {
    if (!active(scan?.status)) return;
    const timer = setInterval(() => tock(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [scan?.status]);
  if (!scan) return <Status state={s} />;
  const info = scan.summary;
  return (
    <>
      <Heading title="Analysis" kicker={"Scan / " + short(id)}>
        {scan.report_id ? (
          <Button asChild>
            <Link href={"/app/reports/" + scan.report_id}>
              View report <ArrowRight size={17} />
            </Link>
          </Button>
        ) : active(scan.status) ? (
          <Button
            variant="outline"
            disabled={act.busy}
            onClick={() =>
              act.run(async () => {
                await send(path + "/cancel");
                s.reload();
              })
            }
          >
            Cancel analysis
          </Button>
        ) : (
          <Start />
        )}
      </Heading>
      {act.error}
      <div className="panel stack">
        <div className="row">
          <h3>{scan.target}</h3>
          <Badge value={scan.status} />
        </div>
        <p>
          {scan.mode} · {date(scan.started_at || scan.created_at)} ·{" "}
          {duration(scan)}
        </p>
        <small className="mono">{scan.id}</small>
        <div className="stats">
          {[
            [info.files, "Files"],
            [info.dependencies, "Dependencies"],
            [scan.count, "Findings"],
            [scan.verified, "Verified"],
          ].map(([n, label]) => (
            <div key={label}>
              <b>{n ?? "—"}</b>
              <p>{label}</p>
            </div>
          ))}
        </div>
        {info.languages && (
          <p>
            {Object.entries(info.languages)
              .map(([k, v]) => k + " × " + v)
              .join("   /   ")}
          </p>
        )}
        {info.errors?.map((m: string) => (
          <p key={m} role="alert">
            {m}
          </p>
        ))}
        {info.packages?.length > 0 && (
          <details>
            <summary>
              Dependency inventory · {info.packages.length} shown
            </summary>
            {info.packages.map((p: any, i: number) => (
              <p className="mono" key={i}>
                {p.name} {p.version} · {p.file}
              </p>
            ))}
          </details>
        )}
      </div>
      <div className="panel stack mt-5">
        <h3>Activity</h3>
        {trouble && <p role="alert">Event stream interrupted. Reconnecting…</p>}
        {events.map((ev) => (
          <div className="log" key={ev.id}>
            <time>{new Date(ev.created_at).toLocaleTimeString()}</time>
            <b>{ev.stage}</b>
            <p>{ev.message}</p>
          </div>
        ))}
        {scan.tools.map((t: any) => (
          <small key={t.id} className="mono">
            {t.tool} / {t.status} / {t.duration_ms} ms
          </small>
        ))}
      </div>
      <h3 className="my-6">Findings</h3>
      <Status state={findings} />
      {findings.data && <FindingRows items={findings.data} />}
    </>
  );
}
export function ScanRows({
  items,
  full = false,
}: {
  items: any[];
  full?: boolean;
}) {
  const projects = useResource("projects");
  return items.length ? (
    <div className="tableframe">
      <table>
        <thead>
          <tr>
            {[
              "Target",
              "Project",
              "Type",
              "Status",
              "Findings",
              "Started",
              ...(full ? ["Finished", "Duration", "Report"] : []),
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((s) => (
            <tr key={s.id}>
              <td>
                <Link href={"/app/scans/" + s.id}>{s.target}</Link>
                <small className="mono">{short(s.id)}</small>
              </td>
              <td>
                {projects.data?.find((p: any) => p.id === s.project_id)?.name}
              </td>
              <td>{s.mode}</td>
              <td>
                <Badge value={s.status} />
              </td>
              <td>{s.count}</td>
              <td>{date(s.started_at || s.created_at)}</td>
              {full && (
                <>
                  <td>{date(s.finished_at)}</td>
                  <td>{duration(s)}</td>
                  <td>
                    {s.report_id ? (
                      <Link href={"/app/reports/" + s.report_id}>Open</Link>
                    ) : (
                      "—"
                    )}
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty
      title="No analyses yet"
      body="Create a project and attach your first authorized file."
      action
    />
  );
}
export function History() {
  const [offset, set] = useState(0),
    [a, left] = useState(""),
    [b, right] = useState("");
  const scans = useResource("scans?limit=20&offset=" + offset, 12000);
  const before = useResource(a ? "scans/" + a + "/findings" : ""),
    after = useResource(b ? "scans/" + b + "/findings" : "");
  const diff = (first: any[], second: any[]) =>
    first.filter((f) => !second.some((g) => g.fingerprint === f.fingerprint));
  return (
    <>
      <Heading title="Scan history" kicker="Workspace">
        <Start />
      </Heading>
      <Status state={scans} />
      {scans.data && (
        <>
          <ScanRows items={scans.data.items} full />
          <Pager offset={offset} set={set} total={scans.data.total} />
          <details className="panel mt-6">
            <summary>Compare assessments</summary>
            <div className="formgrid mt-5">
              {[a, b].map((v, i) => (
                <label key={i}>
                  {i ? "Newer assessment" : "Baseline"}
                  <select
                    value={v}
                    onChange={(e) => (i ? right : left)(e.target.value)}
                  >
                    <option value="">Select from this page</option>
                    {scans.data.items
                      .filter((s: any) => s.report_id)
                      .map((s: any) => (
                        <option key={s.id} value={s.id}>
                          {s.target} · {short(s.id)}
                        </option>
                      ))}
                  </select>
                </label>
              ))}
            </div>
            {before.data && after.data && (
              <>
                <h3 className="my-4">Newly present</h3>
                <FindingRows items={diff(after.data, before.data)} />
                <h3 className="my-4">No longer present</h3>
                <p>Check coverage before marking an item resolved.</p>
                <FindingRows items={diff(before.data, after.data)} />
              </>
            )}
          </details>
        </>
      )}
    </>
  );
}
