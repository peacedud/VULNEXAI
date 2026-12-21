"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { send, short, date } from "./shared";
import { Button } from "./ui/button";
import { Heading, FindingRows, Pager, levels, Badge } from "./Analysis";
import { useResource, Status, useAction } from "./resource";
import dynamic from "next/dynamic";

const Editor = dynamic(
  async () => {
    const { default: Editor, loader } = await import("@monaco-editor/react");
    loader.config({ paths: { vs: "/vs" } });
    return Editor;
  },
  { ssr: false },
);
export function Findings() {
  const [q, search] = useState(""),
    [term, debounce] = useState(""),
    [severity, rate] = useState(""),
    [state, choose] = useState(""),
    [sort, order] = useState("created_at"),
    [offset, set] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => {
      debounce(q);
      set(0);
    }, 250);
    return () => clearTimeout(t);
  }, [q]);
  const result = useResource(
    "findings?" +
      new URLSearchParams({
        q: term,
        severity,
        state,
        sort,
        asc: String(sort !== "created_at"),
        offset: String(offset),
      }),
  );
  const tools = useResource("tools/status");
  return (
    <>
      <Heading title="Findings" kicker="Evidence review" />
      <div className="filters">
        <input
          type="search"
          placeholder="Search findings"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Severity"
          value={severity}
          onChange={(e) => {
            rate(e.target.value);
            set(0);
          }}
        >
          <option value="">All severities</option>
          {levels.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Review status"
          value={state}
          onChange={(e) => {
            choose(e.target.value);
            set(0);
          }}
        >
          <option value="">All states</option>
          {tools.data?.states.map((s: string) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Sort findings"
          value={sort}
          onChange={(e) => {
            order(e.target.value);
            set(0);
          }}
        >
          <option value="created_at">Newest first</option>
          <option value="title">Title</option>
          <option value="component">Component</option>
          <option value="state">Status</option>
        </select>
      </div>
      <Status state={result} />
      {result.data && (
        <>
          <FindingRows items={result.data.items} />
          <Pager total={result.data.total} offset={offset} set={set} />
        </>
      )}
    </>
  );
}
export function Detail({ id }: { id: string }) {
  const res = useResource("findings/" + id),
    tools = useResource("tools/status"),
    act = useAction();
  const f = res.data;
  if (!f) return <Status state={res} />;
  const code = JSON.stringify(f.evidence, null, 2);
  return (
    <>
      <Heading title={f.title} kicker={"Finding / " + short(id)}>
        <Badge value={f.severity} />
      </Heading>
      <div className="columns">
        <div className="stack">
          <div className="stack panel">
            <h3>
              {f.component}
              {f.line ? " · Line " + f.line : ""}
            </h3>
            <p>{f.justification}</p>
            <div className="mono">
              {[f.source, f.rule, f.cwe, f.cve].filter(Boolean).join(" / ")}
            </div>
            <p>
              {f.confidence} confidence · {f.state}
            </p>
            <Link className="textlink" href={"/app/scans/" + f.scan_id}>
              Assessment {short(f.scan_id)} →
            </Link>
          </div>
          <div className="stack panel">
            <h3>Evidence</h3>
            <p>
              Sanitized metadata only. Original messages and source are
              withheld.
            </p>
            <Editor
              height="240px"
              language="plaintext"
              theme={
                document.documentElement.dataset.theme === "dark"
                  ? "vs-dark"
                  : "vs"
              }
              value={code}
              loading={<pre>{code}</pre>}
              options={{
                readOnly: true,
                minimap: { enabled: false },
                automaticLayout: true,
                wordWrap: "on",
                scrollBeyondLastLine: false,
                fontSize: 13,
              }}
            />
            <h3>Impact</h3>
            <p>{f.impact}</p>
            <h3>Remediation</h3>
            <p>{f.recommendation}</p>
            {f.advice && (
              <>
                <h3>AI review guidance</h3>
                <p>{f.advice}</p>
              </>
            )}
          </div>
        </div>
        <aside className="panel stack">
          <h3>Human review</h3>
          <form
            className="stack"
            key={f.reviews.length}
            onSubmit={(e) => {
              e.preventDefault();
              const values = Object.fromEntries(new FormData(e.currentTarget));
              act.run(async () => {
                await send("findings/" + id + "/review", values, "PATCH");
                res.reload();
              });
            }}
          >
            <label>
              Review status
              <select name="state" defaultValue={f.state}>
                {(tools.data?.states || [f.state]).map((s: string) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
            <label>
              Review note
              <textarea
                name="note"
                required
                maxLength={1200}
                placeholder="Record your supporting evidence."
              />
            </label>
            <small>
              For controlled verification, record the environment, expected
              behavior, and observed result.
            </small>
            {act.error}
            <Button disabled={act.busy}>Save review</Button>
          </form>
          {f.reviews.map((r: any) => (
            <div key={r.id} className="border-t pt-4">
              <strong>{r.state}</strong>
              <small>{date(r.created_at)}</small>
              <p>{r.note}</p>
            </div>
          ))}
        </aside>
      </div>
    </>
  );
}
