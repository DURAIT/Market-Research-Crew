const INITIALS = {
  "Market Researcher": "MR",
  "Review Analyst": "RA",
  "Strategy Analyst": "SA",
  "Report Writer": "RW",
  "Research Manager": "MG",
  Crew: "GR",
};

export default function ProgressFeed({ events }) {
  if (!events.length) {
    return (
      <div className="feed-empty" data-testid="progress-feed">
        <p>Waiting for the first step.</p>
      </div>
    );
  }
  return (
    <ol className="feed" data-testid="progress-feed" aria-live="polite">
      {events.map((event, index) => (
        <li
          key={event.id ?? index}
          className={`feed-item is-${event.type || "status"}${index === events.length - 1 ? " is-latest" : ""}`}
        >
          <span className={`avatar avatar-${(event.agent || "crew").toLowerCase().replace(/\s+/g, "-")}`}>
            {INITIALS[event.agent] || "•"}
          </span>
          <div>
            <p className="feed-meta">
              <span>{event.agent}</span>
              <span className="dot" aria-hidden="true" />
              <span className="stage-pill">{event.stage}</span>
            </p>
            <p className="feed-message">{event.message}</p>
            {event.detail ? <p className="feed-detail">{event.detail}</p> : null}
          </div>
        </li>
      ))}
    </ol>
  );
}
