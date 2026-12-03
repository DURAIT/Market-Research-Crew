import { useEffect, useRef, useState } from "react";
import { getCrew, getHealth, startRun, streamRun } from "./api.js";
import IdeaForm from "./components/IdeaForm.jsx";
import ProgressFeed from "./components/ProgressFeed.jsx";
import ReportView from "./components/ReportView.jsx";
import Roster from "./components/Roster.jsx";
import StepTracker from "./components/StepTracker.jsx";

export default function App() {
  const [health, setHealth] = useState(null);
  const [roster, setRoster] = useState(null);
  const [bootError, setBootError] = useState("");
  const [phase, setPhase] = useState("idle");
  const [events, setEvents] = useState([]);
  const [active, setActive] = useState("idea");
  const [report, setReport] = useState("");
  const [audit, setAudit] = useState(null);
  const [downloads, setDownloads] = useState(null);
  const [runMeta, setRunMeta] = useState(null);
  const [error, setError] = useState("");
  const [panel, setPanel] = useState("progress");
  const [starting, setStarting] = useState(false);
  const stopRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getHealth(), getCrew()])
      .then(([healthBody, crewBody]) => {
        if (cancelled) return;
        setHealth(healthBody);
        setRoster(crewBody);
      })
      .catch((err) => {
        if (!cancelled) setBootError(err.message || "Could not reach the API.");
      });
    return () => {
      cancelled = true;
      stopRef.current?.();
    };
  }, []);

  function reset() {
    stopRef.current?.();
    stopRef.current = null;
    setPhase("idle");
    setEvents([]);
    setActive("idea");
    setReport("");
    setAudit(null);
    setDownloads(null);
    setRunMeta(null);
    setError("");
    setPanel("progress");
  }

  async function onStart(body) {
    stopRef.current?.();
    setError("");
    setStarting(true);
    let created;
    try {
      created = await startRun(body);
    } catch (err) {
      setStarting(false);
      throw err;
    }
    setPhase("running");
    setEvents([]);
    setActive("idea");
    setReport("");
    setAudit(null);
    setDownloads(null);
    setPanel("progress");
    setRunMeta({
      idea: body.idea,
      city: body.city,
      process: body.process,
      dry_run: created.dry_run,
      id: created.id,
    });
    setStarting(false);
    stopRef.current = streamRun(created.id, {
      onEvent: (event) => {
        setEvents((current) => (current.some((item) => item.id === event.id) ? current : [...current, event]));
        if (event.stage) setActive(event.stage);
      },
      onDone: (bodyDone) => {
        setPhase("done");
        setReport(bodyDone.report_md || "");
        setAudit(bodyDone.audit || null);
        setDownloads(bodyDone.downloads || null);
        setActive("deliver");
        setPanel("report");
        if (Array.isArray(bodyDone.events)) setEvents(bodyDone.events);
      },
      onError: (bodyError) => {
        setPhase("error");
        setError(bodyError.error || bodyError.detail || "The crew stopped before the report was ready.");
        if (Array.isArray(bodyError.events)) setEvents(bodyError.events);
      },
    });
  }

  const liveReady = Boolean(health?.live_ready);
  const working = phase === "running";

  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <Leaf />
          <div>
            <p className="brand-name">Grove</p>
            <p className="brand-sub">Founder research crew</p>
          </div>
        </div>
        <StepTracker active={active} phase={phase} />
        <p className="rail-foot">
          Four agents. Sequential by default.
          <br />
          Every price in a live report links back to the page it came from.
        </p>
      </aside>

      <main className="stage">
        <header className="top">
          <div>
            <p className="kicker">Market desk</p>
            <h1>
              {runMeta ? (
                <>
                  {runMeta.idea}
                  <span> in {runMeta.city}</span>
                </>
              ) : (
                <>
                  See who already sells it,
                  <span> and where the gap is.</span>
                </>
              )}
            </h1>
          </div>
          {phase !== "idle" ? (
            <button type="button" className="ghost" onClick={reset} data-testid="new-brief">
              New brief
            </button>
          ) : null}
        </header>

        {bootError ? <p className="banner is-error">{bootError}</p> : null}

        {phase === "idle" ? (
          <>
            <IdeaForm liveReady={liveReady} busy={working || starting} onStart={onStart} />
            <Roster roster={roster} />
          </>
        ) : (
          <section className="work">
            <div className="work-switch" role="tablist" aria-label="Run views">
              <button
                type="button"
                role="tab"
                aria-selected={panel === "progress"}
                className={panel === "progress" ? "is-on" : ""}
                onClick={() => setPanel("progress")}
              >
                Progress
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={panel === "report"}
                className={panel === "report" ? "is-on" : ""}
                onClick={() => setPanel("report")}
                disabled={!report}
              >
                Report
              </button>
              <span className={`run-chip is-${phase}`}>
                {phase === "running" && "Working"}
                {phase === "done" && (runMeta?.dry_run ? "Dry run ready" : "Report ready")}
                {phase === "error" && "Stopped"}
              </span>
            </div>

            {error ? <p className="banner is-error">{error}</p> : null}

            {panel === "report" && report ? (
              <ReportView
                markdown={report}
                audit={audit}
                downloads={downloads}
                dryRun={Boolean(runMeta?.dry_run)}
              />
            ) : (
              <ProgressFeed events={events} />
            )}
          </section>
        )}
      </main>
    </div>
  );
}

function Leaf() {
  return (
    <svg className="leaf" viewBox="0 0 48 48" aria-hidden="true">
      <rect width="48" height="48" rx="14" fill="#1c4334" />
      <path d="M24 36c0-9 6-14 13-16-5 9-5 15-13 16z" fill="#d7eadb" />
      <path d="M24 36c0-9-6-14-13-16 5 9 5 15 13 16z" fill="#8fbc94" />
      <path d="M24 12c1.2 6 1.2 12 0 18" stroke="#e7f2e4" strokeWidth="1.8" fill="none" />
    </svg>
  );
}
