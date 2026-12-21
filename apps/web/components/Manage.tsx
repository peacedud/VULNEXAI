"use client";
import { useState } from "react";
import Link from "next/link";
import { send, Theme, date, short } from "./shared";
import { Heading } from "./Analysis";
import { useResource, Status, useAction } from "./resource";
import { Button } from "./ui/button";

export function Settings({ user, reload }: any) {
  const act = useAction(),
    del = useAction(),
    tools = useResource("tools/status");
  const [saved, ok] = useState(false);
  return (
    <>
      <Heading title="Settings" kicker="Workspace" />
      <div className="columns">
        <div className="stack">
          <form
            className="panel stack"
            onChange={() => ok(false)}
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              act.run(async () => {
                await send(
                  "me",
                  {
                    name: form.get("name"),
                    retention: Number(form.get("retention")),
                    notifications: form.has("notifications"),
                  },
                  "PATCH",
                );
                ok(true);
                reload();
              });
            }}
          >
            <h3>Profile</h3>
            <p>{user.email}</p>
            <small className="mono">{user.id}</small>
            <label>
              Display name
              <input
                name="name"
                required
                defaultValue={user.name}
                maxLength={80}
              />
            </label>
            <label>
              Retention in days
              <input
                type="number"
                name="retention"
                min={1}
                max={user.max_retention}
                required
                defaultValue={user.retention}
              />
              <small>
                Historical assessments and their reports expire together.
              </small>
            </label>
            <label className="check">
              <input
                type="checkbox"
                name="notifications"
                defaultChecked={user.notifications}
              />
              Show new completion notices in the dashboard
            </label>
            <Button disabled={act.busy}>Save preferences</Button>
            {act.error}
            {saved && <p role="status">Preferences saved.</p>}
          </form>
          <details className="panel">
            <summary>Delete workspace account</summary>
            <form
              className="stack mt-4"
              onSubmit={(e) => {
                e.preventDefault();
                const confirm = new FormData(e.currentTarget).get("confirm");
                del.run(async () => {
                  await send("me", { confirm }, "DELETE");
                  localStorage.removeItem("signed");
                  location.replace("/");
                });
              }}
            >
              <p>
                Permanently delete your workspace profile and all projects,
                findings, and reports. External identity accounts are managed
                separately.
              </p>
              <label>
                Type your email to confirm
                <input name="confirm" type="email" required />
              </label>
              {del.error}
              <Button variant="danger" disabled={del.busy}>
                Delete account and data
              </Button>
            </form>
          </details>
        </div>
        <aside className="panel stack">
          <div className="row">
            <strong>Theme</strong>
            <Theme />
          </div>
          <h3>Analysis services</h3>
          <Status state={tools} />
          {tools.data && (
            <>
              <p>
                AI provider ·{" "}
                {tools.data.ai ? tools.data.provider : "Not configured"}
              </p>
              <p>
                Administrators manage provider keys and models on the server.
              </p>
              <p>
                Repository integration uses exported ZIP or SARIF files. No
                access token required.
              </p>
              <p>
                {user.concurrency} concurrent jobs · {user.timeout} seconds per
                job · {user.max_upload / 1048576} MB per input
              </p>
            </>
          )}
        </aside>
      </div>
    </>
  );
}
export function Projects() {
  const state = useResource("projects"),
    act = useAction();
  const [edit, select] = useState<any>();
  return (
    <>
      <Heading kicker="Workspace" title="Projects" />
      <div className="columns">
        <div className="stack">
          <Status state={state} />
          {state.data?.length === 0 && (
            <p>Use the project form to create your first private project.</p>
          )}
          {state.data?.map((p: any) => (
            <div key={p.id} className="panel stack">
              <div className="row">
                <h3>{p.name}</h3>
                <button className="textlink" onClick={() => select(p)}>
                  Edit
                </button>
              </div>
              {p.description && <p>{p.description}</p>}
              <small>{date(p.created_at)}</small>
              <Link href={"/app/new?project=" + p.id} className="textlink">
                New analysis →
              </Link>
            </div>
          ))}
        </div>
        <form
          className="panel stack"
          key={edit?.id || "new"}
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            act.run(async () => {
              await send(
                edit ? "projects/" + edit.id : "projects",
                Object.fromEntries(new FormData(form)),
                edit ? "PATCH" : "POST",
              );
              form.reset();
              select(null);
              state.reload();
            });
          }}
        >
          <h3>{edit ? "Edit project" : "Create project"}</h3>
          <label>
            Project name
            <input
              name="name"
              defaultValue={edit?.name}
              required
              maxLength={80}
            />
          </label>
          <label>
            Description
            <textarea
              name="description"
              defaultValue={edit?.description}
              maxLength={600}
            />
          </label>
          {act.error}
          <Button disabled={act.busy}>
            {edit ? "Save changes" : "Create project"}
          </Button>
          {edit && (
            <>
              <button type="button" onClick={() => select(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="red"
                onClick={() => {
                  if (
                    confirm(
                      "Delete this project, including all scans and reports?",
                    )
                  )
                    act.run(async () => {
                      await send("projects/" + edit.id, {}, "DELETE");
                      state.reload();
                      select(null);
                    });
                }}
              >
                Delete project
              </button>
            </>
          )}
        </form>
      </div>
    </>
  );
}
export function Admin() {
  const state = useResource("admin"),
    programs = useResource("programs"),
    a = useAction(),
    d = state.data;
  if (!d) return <Status state={state} />;
  return (
    <>
      <Heading title="Administration" kicker="Restricted">
        <Button onClick={state.reload}>Refresh</Button>
      </Heading>
      <div className="stack">
        <div className="panel stack">
          <h3>System health</h3>
          <p>Workers · {d.workers.join(", ") || "No response"}</p>
          <p>
            Queued · {d.queued ?? "Unavailable"} / Failures ·{" "}
            {d.statuses.Failed || 0} / Partial · {d.statuses.Partial || 0}
          </p>
          <p>
            Offline inventory and SARIF import · AI {d.provider}{" "}
            {d.configured ? "configured" : "unavailable"}
          </p>
        </div>
        {a.error}
        <div className="panel stack">
          <h3>Accounts</h3>
          {d.users.map((p: any) => (
            <div className="row" key={p.id}>
              <span>{p.email}</span>
              {!p.admin && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    a.run(async () => {
                      await send(
                        "admin/users/" + p.id,
                        { disabled: !p.disabled },
                        "PATCH",
                      );
                      state.reload();
                    })
                  }
                >
                  {p.disabled ? "Enable" : "Disable"}
                </Button>
              )}
            </div>
          ))}
        </div>
        <form
          className="panel stack"
          onSubmit={(e) => {
            e.preventDefault();
            const f = e.currentTarget;
            a.run(async () => {
              await send("admin/programs", Object.fromEntries(new FormData(f)));
              programs.reload();
              state.reload();
              f.reset();
            });
          }}
        >
          <h3>Add program</h3>
          {["name", "url", "description", "submission"].map((k) => (
            <label key={k}>
              {k}
              <input name={k} required />
            </label>
          ))}
          <Button disabled={a.busy}>Add official reference</Button>
        </form>
        <form
          className="panel stack"
          onSubmit={(e) => {
            e.preventDefault();
            const f = e.currentTarget,
              t = new FormData(f),
              values = (k: string) =>
                String(t.get(k))
                  .split("\n")
                  .map((v) => v.trim())
                  .filter(Boolean);
            a.run(async () => {
              await send("admin/programs/" + t.get("id") + "/policies", {
                source: t.get("source"),
                disclosure: t.get("disclosure"),
                allowed: values("allowed"),
                excluded: values("excluded"),
                prohibited: values("prohibited"),
                methods: t.has("permit") ? ["Offline review"] : [],
                days: Number(t.get("days")),
              });
              programs.reload();
              state.reload();
              f.reset();
            });
          }}
        >
          <h3>Record a policy version</h3>
          <p>
            Policy content appears in the public directory. Only record verified
            public information.
          </p>
          <label>
            Program
            <select name="id">
              {programs.data?.map((p: any) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Official policy URL
            <input name="source" type="url" required />
          </label>
          <label>
            Days valid
            <input name="days" type="number" min={1} max={30} required />
          </label>
          {["allowed", "excluded", "prohibited", "disclosure"].map((k) => (
            <label key={k}>
              {k} · one entry per line
              <textarea name={k} required={k === "disclosure"} />
            </label>
          ))}
          <label className="check">
            <input name="permit" type="checkbox" />
            Policy explicitly permits offline review
          </label>
          <Button disabled={a.busy}>Publish policy record</Button>
        </form>
        <div className="panel stack">
          <h3>Audit trail</h3>
          {d.audit.map((x: any) => (
            <p key={x.id}>
              {date(x.created_at)} · {short(x.actor)} · {x.action} · {x.subject}
            </p>
          ))}
        </div>
      </div>
    </>
  );
}
