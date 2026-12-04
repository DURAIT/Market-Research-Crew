const TOOL_LABEL = {
  SerperDevTool: "Serper search",
  ScrapeWebsiteTool: "Website scraper",
  FileWriterTool: "File writer",
};

export default function Roster({ roster }) {
  if (!roster) return null;
  return (
    <section className="roster">
      <div className="section-head">
        <p className="kicker">The crew</p>
        <h2>Four specialists, then a report you can hand to a founder.</h2>
      </div>
      <div className="roster-grid">
        {roster.agents.map((agent) => (
          <article key={agent.role} className="roster-card">
            <p className="role">{agent.role}</p>
            <p>{agent.goal.replaceAll("{idea}", "the idea").replaceAll("{city}", "the city")}</p>
            <ul>
              {agent.tools.length ? (
                agent.tools.map((tool) => <li key={tool}>{TOOL_LABEL[tool] || tool}</li>)
              ) : (
                <li>
                  {agent.role === "Report Writer"
                    ? "No tools · the app saves report.md"
                    : "No tools · reasons from the first two"}
                </li>
              )}
            </ul>
          </article>
        ))}
      </div>
      <p className="manager-note">
        Hierarchical mode adds a {roster.manager.role}, who delegates and sends work back when a price has no source.
      </p>
    </section>
  );
}
