import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  ArrowUpRight,
  Layers3,
  FileCheck2,
  Workflow,
  LockKeyhole,
} from "lucide-react";
import { Logo, Header, Footer, modes } from "./shared";
import Diagram from "./Diagram";
import { Button } from "./ui/button";
export default function Home() {
  return (
    <>
      <Header />
      <main className="wrap">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <i />
              AI-assisted security analysis
            </div>
            <h1>
              Discover.
              <br />
              Verify.
              <br />
              <span>Secure.</span>
            </h1>
            <p>
              Turn source code and security findings into evidence‑based reports
              with AI-assisted review.
            </p>
            <div className="flex gap-3 actions">
              <Button asChild>
                <Link href="/app/new">
                  Start analysis <ArrowRight size={19} />
                </Link>
              </Button>
              <Button asChild variant="outline">
                <Link href="/docs">
                  <BookOpen size={18} /> Documentation
                </Link>
              </Button>
            </div>
          </div>
          <Diagram />
        </section>
        <section
          className="methods"
          id="platform"
          aria-label="Analysis methods"
        >
          {modes.map((m, i) => (
            <Link
              href={"/app/new?mode=" + m.label}
              className="method"
              key={m.label}
            >
              <div className="flex justify-between items-start">
                <m.icon strokeWidth={1.6} size={31} />
                <ArrowUpRight className="corner" size={21} />
              </div>
              <h3>{m.name}</h3>
              <p>{m.description}</p>
            </Link>
          ))}
        </section>
        <section id="workflow" className="split">
          <div>
            <div className="eyebrow">
              <i />
              Workflow
            </div>
            <h2>How it works.</h2>
          </div>
          <div>
            {[
              [
                "Define the scope",
                "Start a private project, record your authorization, and attach a source export or security report.",
              ],
              [
                "Review the evidence",
                "Compare imported findings, inspect file references and record your assessment. Optional AI guidance helps you plan the review.",
              ],
              [
                "Share a report",
                "Choose findings, redact locations, and approve the draft. Export to PDF, Markdown, CSV, JSON, or SARIF.",
              ],
            ].map(([title, body], i) => (
              <article key={i}>
                <span className="tag">0{i + 1}</span>
                <div>
                  <h3>{title}</h3>
                  <p>{body}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
        <section id="capabilities" className="split">
          <div>
            <div className="eyebrow">
              <i />
              Capabilities
            </div>
            <h2>Built for review.</h2>
          </div>
          <div>
            {[
              [
                Layers3,
                "Source inventory",
                "Map languages and dependencies from source files and exported repositories. Includes Python requirements, npm manifests, and CycloneDX JSON.",
              ],
              [
                Workflow,
                "Finding management",
                "Bring in existing SARIF results, reconcile duplicate evidence, and compare changes across assessments.",
              ],
              [
                FileCheck2,
                "Human verification",
                "Record verification evidence and separate confirmed results from items that need more context.",
              ],
              [
                LockKeyhole,
                "Responsible disclosure",
                "Check program references before review. Private uploads stay offline and reports are never submitted automatically.",
              ],
            ].map(([Icon, title, body]: any) => (
              <article key={title}>
                <Icon size={23} />
                <div>
                  <h3>{title}</h3>
                  <p>{body}</p>
                </div>
              </article>
            ))}
            <Link className="textlink" href="/programs">
              Explore programs <ArrowRight size={16} />
            </Link>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
