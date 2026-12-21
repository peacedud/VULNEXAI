"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Sun,
  Moon,
  X,
  Menu,
  ArrowUpRight,
  ChevronDown,
  Globe,
  GitFork,
  FileUp,
} from "lucide-react";
import { Button } from "./ui/button";
export const modes = [
  {
    label: "Website",
    name: "Website URL",
    icon: Globe,
    description: "Review an existing assessment for an authorized website.",
  },
  {
    label: "Repository",
    name: "Repository URL",
    icon: GitFork,
    description: "Map an exported repository to its files and dependencies.",
  },
  {
    label: "File",
    name: "File upload",
    icon: FileUp,
    description: "Inspect a source file, ZIP archive, or SARIF report.",
  },
];
export function Logo() {
  return (
    <Link className="logo" href="/" aria-label="Vulnex AI home">
      <svg viewBox="0 0 40 34" width="36" height="32" fill="currentColor">
        <path d="M0 2h10l16 30H16zm30 0h10L27 28l-5-10z" />
        <path d="M14 2h12l-6 12z" fill="var(--red)" />
      </svg>
      VULNEX AI
      <i />
    </Link>
  );
}
export function Theme() {
  const [dark, set] = useState(false);
  useEffect(() => set(document.documentElement.dataset.theme === "dark"), []);
  return (
    <button
      type="button"
      aria-label={dark ? "Use light theme" : "Use dark theme"}
      className="icon"
      onClick={() => {
        const next = dark ? "light" : "dark";
        document.documentElement.dataset.theme = next;
        localStorage.setItem("theme", next);
        set(!dark);
      }}
    >
      {dark ? <Sun size={19} /> : <Moon size={19} />}
    </button>
  );
}
export function Header() {
  const [menu, toggle] = useState(false),
    [drop, open] = useState(false),
    [signed, sign] = useState(false);
  useEffect(() => {
    sign(localStorage.getItem("signed") === "1");
  }, []);
  return (
    <header className="mast">
      <div className="wrap bar">
        <Logo />
        <nav
          className={menu ? "open" : ""}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              open(false);
              toggle(false);
            }
          }}
        >
          <div
            className="platform"
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) open(false);
            }}
          >
            <button aria-expanded={drop} onClick={() => open(!drop)}>
              Platform <ChevronDown size={14} />
            </button>
            {drop && (
              <div className="drop">
                {modes.map((m) => (
                  <Link
                    onClick={() => open(false)}
                    key={m.label}
                    href={"/app/new?mode=" + m.label}
                  >
                    <m.icon size={18} />
                    {m.name}
                  </Link>
                ))}
                <Link
                  href="/#capabilities"
                  onClick={() => {
                    toggle(false);
                    open(false);
                  }}
                >
                  Capabilities <ArrowUpRight size={16} />
                </Link>
              </div>
            )}
          </div>
          <Link href="/#workflow" onClick={() => toggle(false)}>
            How it works
          </Link>
          <Link href="/programs">Programs</Link>
          <Link href="/docs">Documentation</Link>
          {!signed && (
            <Link className="mob" href="/login">
              Sign in
            </Link>
          )}
        </nav>
        <div className="bar-right">
          <Theme />
          <span className="divider" />
          {!signed && (
            <Link className="signin" href="/login">
              Sign in
            </Link>
          )}
          <Button asChild size="sm">
            <Link href={signed ? "/app" : "/register"}>
              {signed ? "Dashboard" : "Get started"}
              <ArrowUpRight size={17} />
            </Link>
          </Button>
          <button
            aria-label="Toggle navigation"
            className="icon mob"
            onClick={() => toggle(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
export function Footer() {
  return (
    <footer>
      <div className="wrap flex flex-wrap justify-between items-center gap-6">
        <Logo />
        <Link href="/docs">Documentation</Link>
        <Link href="/programs">Programs</Link>
        <Link href="/terms">Terms of use</Link>
        <span>© {new Date().getFullYear()} VULNEX AI</span>
      </div>
    </footer>
  );
}
export const date = (s: string) =>
  s
    ? new Date(s).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—";
export const short = (id: string) => id?.slice(0, 8).toUpperCase();

export async function api(path: string, options: RequestInit = {}) {
  const r = await fetch("/api/v1/" + path, {
    ...options,
    headers: {
      "X-Vulnex": "1",
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
    cache: "no-store",
  });
  if (!r.ok) {
    let msg = "Service unavailable. Check the API connection.";
    try {
      msg = (await r.json()).detail || msg;
    } catch {}
    throw Object.assign(new Error(msg), { status: r.status });
  }
  if (r.headers.get("content-disposition")) return r.blob();
  return r.json();
}
export const send = (path: string, body: unknown = {}, method = "POST") =>
  api(path, { method, body: JSON.stringify(body) });
