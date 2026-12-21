"use client";
import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ArrowRight, ArrowUpRight, BookOpen, Plus } from "lucide-react";
import { api, date, send, Header, Footer } from "./shared";
import { Button } from "./ui/button";
import { useResource, Status } from "./resource";

export function Auth({ register }: { register: boolean }) {
  const [cfg, set] = useState<any>(),
    [problem, fail] = useState(""),
    [notice, tell] = useState(""),
    [reset, resetMode] = useState(false),
    [recover, recoverMode] = useState(false);
  const router = useRouter();
  const {
    register: field,
    handleSubmit,
    formState: { isSubmitting },
    getValues,
  } = useForm();
  const [next, path] = useState("/app");
  const [provider, init] = useState<any>();
  function finish(dest = next) {
    localStorage.setItem("signed", "1");
    sessionStorage.removeItem("vx-terms");
    router.replace(dest);
  }
  useEffect(() => {
    const to = new URLSearchParams(location.search).get("next") || "/app";
    const dest = /^\/app(\/new(\?mode=(File|Website|Repository))?)?$/.test(to)
      ? to
      : "/app";
    path(dest);
    api("auth/config")
      .then(async (config) => {
        set(config);
        if (config.mode === "supabase") {
          const recovery =
            location.hash.includes("type=recovery") ||
            location.search.includes("recovery=1");
          const { createClient } = await import("@supabase/supabase-js");
          const client = createClient(config.url, config.key, {
            auth: { persistSession: false },
          });
          init(client);
          const {
            data: { session },
          } = await client.auth.getSession();
          if (session && recovery) recoverMode(true);
          else if (session) {
            await send("auth/exchange", {
              token: session.access_token,
              terms: sessionStorage.getItem("vx-terms") === "yes",
            });
            finish(dest);
          }
        }
      })
      .catch((e) => fail(e.message));
  }, []);
  async function submit(v: any) {
    fail("");
    tell("");
    try {
      if (!recover && !z.email().safeParse(v.email).success)
        throw Error("Enter a valid email.");
      if ((register || recover) && v.password.length < 12)
        throw Error("Use 12 or more characters.");
      if (cfg.mode === "local") {
        await send(
          register ? "auth/register" : "auth/login",
          register
            ? { ...v, terms: !!v.terms }
            : { email: v.email, password: v.password },
        );
      } else {
        const auth = provider.auth;
        if (reset) {
          const { error } = await auth.resetPasswordForEmail(v.email, {
            redirectTo: location.origin + "/login?recovery=1",
          });
          if (error) throw error;
          tell("Check your email for a reset link.");
          return;
        }
        if (recover) {
          const { error } = await auth.updateUser({ password: v.password });
          if (error) throw error;
          tell("Password updated. Sign in to continue.");
          recoverMode(false);
          return;
        }
        const payload = { email: v.email, password: v.password };
        if (register) sessionStorage.setItem("vx-terms", "yes");
        const { data, error } = register
          ? await auth.signUp({
              ...payload,
              options: {
                data: { name: v.name },
                emailRedirectTo: location.origin + "/login",
              },
            })
          : await auth.signInWithPassword(payload);
        if (error) throw error;
        if (!data.session) {
          tell("Check your email to verify your account.");
          return;
        }
        await send("auth/exchange", {
          token: data.session.access_token,
          terms: !!v.terms,
        });
      }
      finish();
    } catch (e: any) {
      fail(e.message);
    }
  }
  async function oauth(name: string) {
    if (register && !getValues("terms")) return fail("Accept the terms first.");
    if (register) sessionStorage.setItem("vx-terms", "yes");
    const { error } = await provider.auth.signInWithOAuth({
      provider: name,
      options: {
        redirectTo: location.origin + "/login?next=" + encodeURIComponent(next),
      },
    });
    if (error) fail(error.message);
  }
  return (
    <>
      <Header />
      <main className="auth wrap">
        <div>
          <div className="eyebrow">
            <i />
            Private workspace
          </div>
          <h2>
            {reset
              ? "Reset password"
              : recover
                ? "New password"
                : register
                  ? "Create account"
                  : "Sign in"}
            <span className="red">.</span>
          </h2>
          <p>
            {next.startsWith("/app/new")
              ? "Sign in or create an account to start your analysis."
              : register
                ? "Keep your projects, evidence, and reports together."
                : "Continue to your security workspace."}
          </p>
          <form className="stack mt-7" onSubmit={handleSubmit(submit)}>
            {register && (
              <label>
                Full name
                <input
                  {...field("name")}
                  required
                  maxLength={80}
                  autoComplete="name"
                />
              </label>
            )}
            {!recover && (
              <label>
                Email address
                <input
                  {...field("email")}
                  type="email"
                  required
                  autoComplete="email"
                />
              </label>
            )}
            {!reset && (
              <label>
                Password
                <input
                  {...field("password")}
                  type="password"
                  required
                  minLength={register || recover ? 12 : 1}
                  maxLength={128}
                  autoComplete={
                    register || recover ? "new-password" : "current-password"
                  }
                  placeholder={register ? "At least 12 characters" : ""}
                />
              </label>
            )}
            {register && (
              <label className="check">
                <input {...field("terms")} type="checkbox" required />
                <span>
                  I accept the{" "}
                  <Link className="underline" target="_blank" href="/terms">
                    terms of use
                  </Link>
                  .
                </span>
              </label>
            )}
            {problem && <p role="alert">{problem}</p>}
            {notice && <p role="status">{notice}</p>}
            <Button
              disabled={
                isSubmitting || !cfg || (cfg.mode === "supabase" && !provider)
              }
            >
              {reset
                ? "Send reset link"
                : recover
                  ? "Save password"
                  : register
                    ? "Create account"
                    : "Sign in"}
              <ArrowRight size={18} />
            </Button>
            {provider && !recover && !reset && (
              <div className="flex gap-2">
                {["Google", "GitHub"].map((n) => (
                  <Button
                    key={n}
                    type="button"
                    variant="outline"
                    className="flex-1"
                    onClick={() => oauth(n.toLowerCase())}
                  >
                    {n}
                  </Button>
                ))}
              </div>
            )}
            {provider && !register && !recover && (
              <button type="button" onClick={() => resetMode(!reset)}>
                {reset ? "Back to sign in" : "Forgot password?"}
              </button>
            )}
            <p>
              {register ? "Already have an account?" : "New to VULNEX AI?"}{" "}
              <Link
                className="underline"
                href={
                  (register ? "/login" : "/register") +
                  "?next=" +
                  encodeURIComponent(next)
                }
              >
                {register ? "Sign in" : "Create account"}
              </Link>
            </p>
          </form>
        </div>
      </main>
    </>
  );
}
const docs = [
  [
    "Getting started",
    "Create an account, then choose Start analysis. Select a project or create one as you go. Add an authorized file and confirm your right to process it. The worker records each stage. Open the resulting report to select evidence and prepare an export.",
  ],
  [
    "Supported inputs",
    "Upload source text, a ZIP export, requirements.txt, package.json, CycloneDX JSON, or SARIF 2.1.0. Website references require an existing SARIF file. Repository references accept exported material from GitHub, GitLab, and Bitbucket. References are never fetched.",
  ],
  [
    "Tools and coverage",
    "The offline parser counts recognized text files, reads dependency declarations, and flags flexible version declarations for reproducibility review. It imports existing scanner results, groups duplicate records, and checks the first file location against an accompanying source archive. It performs no live testing or vulnerability detection.",
  ],
  [
    "Evidence and AI",
    "Raw messages and snippets are withheld. When configured and enabled, a model receives only rating, confidence, location match and manifest flags for up to 50 items. It chooses review checklists. A human records verification with a supporting note.",
  ],
  [
    "Authorization and bounty scope",
    "Use only exports you have permission to process. For a named program, an administrator must record a current policy permitting offline review of that exact reference. Check the official source first. A listing grants no rights. Never include credentials or personal information in an upload.",
  ],
  [
    "Severity and confidence",
    "Security severity scores from SARIF use thresholds of 9 for Critical, 7 for High, 4 for Medium, and above 0 for Low. A zero score is Informational. Otherwise the tool level sets priority. Confidence reflects the reported precision. Inventory notes are informational.",
  ],
  [
    "Reports and retention",
    "Each finished assessment creates a private draft. Save changes before exporting. Redaction hides targets, component paths, line numbers, evidence and review notes. Check free text and project names separately. A finding review reopens affected drafts. Upload bytes are deleted after processing. Set the review retention period in Settings.",
  ],
  [
    "Known limits",
    "Use UTF-8 text. Archives support up to 1,200 entries, 24 MiB expanded and 8 MiB per entry. Encrypted, nested, or unsafe archives are rejected. The first 200 dependency names appear in the inventory. The finding limit is 500 unique items. A partial result indicates skipped entries or an incomplete step.",
  ],
  [
    "API reference",
    "The versioned API uses the signed-in session. Mutations require the X-Vulnex header set to 1 and a matching browser origin. See the OpenAPI document for request fields, response formats and routes.",
  ],
];
export function Reference({ terms = false }) {
  return (
    <>
      <Header />
      <main className="wrap reading">
        <div className="eyebrow">
          <i />
          VULNEX AI
        </div>
        <h2>{terms ? "Terms of use" : "Documentation"}.</h2>
        {terms ? (
          <div className="stack">
            <h3>Responsible use</h3>
            <p>
              Process only material you own or have explicit permission to
              handle. Follow all program rules. Remove sensitive personal data,
              secrets and credentials before upload. Never use a program listing
              as permission to test a system.
            </p>
            <h3>Data and review</h3>
            <p>
              This workspace stores account and assessment records. The service
              deletes uploaded content after processing. Optional AI review
              sends a limited set of classification fields to the configured
              provider. Check all reports for accuracy and confidentiality
              before sharing. You control any external disclosure.
            </p>
          </div>
        ) : (
          <div className="reader">
            <aside>
              {docs.map(([name], i) => (
                <a key={i} href={"#section-" + i}>
                  {name}
                </a>
              ))}
            </aside>
            <div>
              {docs.map(([name, body], i) => (
                <article key={i} id={"section-" + i}>
                  <h3>{name}</h3>
                  <p>{body}</p>
                </article>
              ))}
              <a
                href="/api/v1/openapi.json"
                target="_blank"
                className="textlink"
              >
                <BookOpen size={16} />
                OpenAPI JSON <ArrowUpRight size={16} />
              </a>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </>
  );
}

export function Programs({ inside = false }) {
  const state = useResource("programs");
  const [search, set] = useState("");
  const list = state.data?.filter((p: any) =>
    (p.name + " " + p.categories.join(" "))
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  const main = (
    <>
      <div className="eyebrow">
        <i />
        Responsible disclosure
      </div>
      <h2>Programs.</h2>
      <p className="mb-7">
        Directory entries do not grant authorization. Check each official policy
        before handling program material.
      </p>
      <input
        type="search"
        className="mb-5"
        placeholder="Search programs and categories"
        value={search}
        onChange={(e) => set(e.target.value)}
      />
      <Status state={state} />
      {list?.length === 0 && <p>No matching program.</p>}
      {list?.map((p: any) => (
        <details className="program" key={p.id}>
          <summary>
            <strong>{p.name}</strong>
            <span className="tag">
              {p.current ? "Policy on file" : "Unverified"}
            </span>
            <Plus size={19} />
          </summary>
          <div className="stack">
            <p>
              {p.description} {p.categories.join(" · ")}
            </p>
            {!p.versions.length && (
              <p>
                No verified assets, exclusions, methods, or disclosure terms on
                file. Program review is blocked.
              </p>
            )}
            {p.versions.map((v: any, i: number) => (
              <div key={i} className="panel">
                <b>
                  {i ? "Prior version" : "Last reviewed"} · {date(v.created_at)}
                </b>
                <p>Expires {date(v.expires)}</p>
                <p>Eligible assets · {v.allowed.join(", ") || "None"}</p>
                <p>Excluded · {v.excluded.join(", ") || "No entries"}</p>
                <p>Permitted · {v.methods.join(", ") || "None"}</p>
                <p>Prohibited · {v.prohibited.join(", ") || "No entries"}</p>
                <p>{v.disclosure}</p>
                <a
                  className="underline"
                  href={v.source}
                  target="_blank"
                  rel="noreferrer"
                >
                  Policy source
                </a>
              </div>
            ))}
            <a
              className="textlink"
              target="_blank"
              rel="noreferrer"
              href={p.url}
            >
              Official program <ArrowUpRight size={16} />
            </a>
            {p.submission !== p.url && (
              <a
                className="textlink"
                target="_blank"
                rel="noreferrer"
                href={p.submission}
              >
                Submission requirements <ArrowUpRight size={16} />
              </a>
            )}
          </div>
        </details>
      ))}
    </>
  );
  return inside ? (
    main
  ) : (
    <>
      <Header />
      <main className="wrap reading">{main}</main>
      <Footer />
    </>
  );
}
