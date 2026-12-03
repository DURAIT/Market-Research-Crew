import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function ReportView({ markdown, audit, downloads, dryRun }) {
  return (
    <article className="report-wrap" data-testid="report-view">
      <header className="report-bar">
        <div>
          <p className="kicker">{dryRun ? "Illustrative dry run" : "Live research"}</p>
          <h2>Founder report</h2>
        </div>
        <div className="downloads">
          <a href={downloads?.markdown} download data-testid="download-md">
            Download Markdown
          </a>
          <a className="solid" href={downloads?.pdf} download data-testid="download-pdf">
            Download PDF
          </a>
        </div>
      </header>
      {audit ? <Audit audit={audit} /> : null}
      <div className="report" data-testid="report-body">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            a: ({ href, children }) => (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            ),
            table: ({ children }) => (
              <div className="table-scroll">
                <table>{children}</table>
              </div>
            ),
          }}
        >
          {markdown || ""}
        </ReactMarkdown>
      </div>
    </article>
  );
}

function Audit({ audit }) {
  const items = [
    ["Six sections", audit.sections_missing?.length === 0],
    ["At least 3 competitors", (audit.competitor_rows || 0) >= 3],
    ["Source links", (audit.source_link_count || 0) >= 1],
  ];
  return (
    <ul className="audit" data-testid="report-audit">
      {items.map(([label, ok]) => (
        <li key={label} className={ok ? "is-ok" : "is-missing"}>
          <span aria-hidden="true">{ok ? "✓" : "!"}</span>
          {label}
          {label.startsWith("At least") ? ` · ${audit.competitor_rows}` : ""}
          {label === "Source links" ? ` · ${audit.source_link_count}` : ""}
        </li>
      ))}
    </ul>
  );
}
