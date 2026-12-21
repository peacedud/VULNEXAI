"use client";
import { useState } from "react";
import Link from "next/link";
import { api, date, send, short } from "./shared";
import { Button } from "./ui/button";
import { Empty, Heading, Pager, Badge } from "./Analysis";
import { useAction, useResource, Status } from "./resource";

export function Reports() {
  const [offset, set] = useState(0);
  const res = useResource("reports?limit=20&offset=" + offset);
  return (
    <>
      <Heading kicker="Disclosure" title="Reports" />
      <Status state={res} />
      {res.data &&
        (res.data.total ? (
          <>
            <div className="tableframe">
              <table>
                <thead>
                  <tr>
                    {[
                      "Assessment target",
                      "Researcher",
                      "Last updated",
                      "Locations",
                      "Status",
                    ].map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {res.data.items.map((r: any) => (
                    <tr key={r.id}>
                      <td>
                        <Link href={"/app/reports/" + r.id}>{r.target}</Link>
                        <small className="mono">{short(r.id)}</small>
                      </td>
                      <td>{r.researcher}</td>
                      <td>{date(r.updated_at)}</td>
                      <td>{r.redacted ? "Redacted" : "Visible"}</td>
                      <td>
                        <Badge value={r.reviewed ? "Reviewed" : "Draft"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager total={res.data.total} offset={offset} set={set} />
          </>
        ) : (
          <Empty
            title="No reports yet"
            body="Each completed or partial analysis creates a report draft."
            action
          />
        ))}
    </>
  );
}
export function Report({ id }: { id: string }) {
  const path = "reports/" + id;
  const state = useResource(path);
  const r = state.data;
  const findings = useResource(r ? "scans/" + r.scan_id + "/findings" : "");
  const [dirty, edit] = useState(false),
    [saved, save] = useState(false);
  const action = useAction();
  if (!r) return <Status state={state} />;
  const doc = r.preview;
  function download(fmt: string) {
    action.run(async () => {
      const file = await api(path + "/export", {
        method: "POST",
        body: JSON.stringify({ format: fmt }),
      });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(file);
      link.download = "vulnex-" + short(id) + "." + fmt;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    });
  }
  return (
    <>
      <Heading title="Security report" kicker={"Report / " + short(id)}>
        <Badge value={r.reviewed ? "Reviewed" : "Draft"} />
      </Heading>
      <div className="columns report-columns">
        <div className="panel stack">
          <div className="eyebrow">
            <i />
            Saved preview
          </div>
          <h3>{doc.project}</h3>
          <p>
            {doc.date} · {doc.target} · {doc.status}
          </p>
          <p>{doc.researcher}</p>
          <h3>Executive summary</h3>
          <p>{doc.summary}</p>
          <p className="whitespace-pre-line">{doc.description}</p>
          <h3>Scope</h3>
          <p>{doc.scope}</p>
          <p>
            {doc.method} {doc.coverage}
          </p>
          <p>{doc.tools}</p>
          {doc.findings.map((x: any) => (
            <div className="border-t pt-4 stack" key={x.id}>
              <div className="row">
                <Link className="textlink" href={"/app/findings/" + x.id}>
                  {x.title} ↗
                </Link>
                <Badge value={x.severity} />
              </div>
              <p>
                {x.component} · {x.state}
              </p>
              <p>{x.justification}</p>
              {x.evidence && <pre>{JSON.stringify(x.evidence, null, 2)}</pre>}
              <p>{x.recommendation}</p>
              {x.review && <p>{x.review}</p>}
            </div>
          ))}
          <h3>Limitations</h3>
          <p>{doc.limitations}</p>
          <p>{doc.conclusion}</p>
        </div>
        <aside className="panel stack">
          <h3>Disclosure draft</h3>
          <Status state={findings} />
          {findings.data && (
            <form
              className="stack"
              key={r.updated_at}
              onChange={() => {
                edit(true);
                save(false);
              }}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                action.run(async () => {
                  await send(
                    path,
                    {
                      researcher: f.get("researcher"),
                      description: f.get("description"),
                      redacted: f.has("redacted"),
                      reviewed: f.has("reviewed"),
                      findings: f.getAll("findings"),
                    },
                    "PATCH",
                  );
                  state.reload();
                  save(true);
                  edit(false);
                });
              }}
            >
              <label>
                Researcher
                <input
                  name="researcher"
                  maxLength={100}
                  defaultValue={r.researcher}
                />
              </label>
              <label>
                Description
                <textarea
                  name="description"
                  maxLength={2500}
                  defaultValue={r.description}
                />
              </label>
              <div>
                <b>Selected findings</b>
                {!findings.data.length && <p>No findings recorded.</p>}
                {findings.data.map((x: any) => (
                  <label className="check mt-3" key={x.id}>
                    <input
                      type="checkbox"
                      name="findings"
                      defaultChecked={doc.findings.some(
                        (v: any) => v.id === x.id,
                      )}
                      value={x.id}
                    />
                    {x.title} · {short(x.id)}
                  </label>
                ))}
              </div>
              <label className="check">
                <input
                  type="checkbox"
                  name="redacted"
                  defaultChecked={r.redacted}
                />
                Redact target, locations, evidence and notes
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  name="reviewed"
                  defaultChecked={r.reviewed}
                />
                I reviewed this report
              </label>
              <Button disabled={action.busy}>Save report</Button>
              {saved && <p role="status">Report saved.</p>}
            </form>
          )}
          {action.error}
          <h3>Export</h3>
          <small>
            {dirty
              ? "Save changes to refresh the preview and export."
              : "Check the project name and free text for sensitive data. No automatic submission."}
          </small>
          <div className="flex flex-wrap gap-2">
            {["pdf", "md", "json", "csv", "sarif"].map((fmt) => (
              <Button
                size="sm"
                variant="outline"
                key={fmt}
                disabled={dirty || action.busy}
                onClick={() => download(fmt)}
              >
                {fmt === "md" ? "Markdown" : fmt.toUpperCase()}
              </Button>
            ))}
          </div>
        </aside>
      </div>
    </>
  );
}
