import { useState } from "react";

const SAMPLE = {
  idea: "Healthy millet meal boxes delivered for lunch",
  city: "Coimbatore",
  target_customer: "Office workers, age 25 to 40",
  known_competitors: "",
};

const EMPTY = {
  idea: "",
  city: "",
  target_customer: "",
  known_competitors: "",
  process: "sequential",
  dry_run: true,
};

export default function IdeaForm({ liveReady, busy, onStart }) {
  const [form, setForm] = useState({ ...EMPTY, dry_run: !liveReady });
  const [localError, setLocalError] = useState("");

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function loadSample() {
    setLocalError("");
    setForm((current) => ({ ...current, ...SAMPLE }));
  }

  async function submit(event) {
    event.preventDefault();
    setLocalError("");
    const idea = form.idea.trim();
    const city = form.city.trim();
    const target = form.target_customer.trim();
    if (idea.length < 3 || city.length < 2 || target.length < 3) {
      setLocalError("Add an idea, a city, and who the customer is.");
      return;
    }
    const known = form.known_competitors
      .split(/[\n,]/)
      .map((item) => item.trim())
      .filter(Boolean);
    try {
      await onStart({
        idea,
        city,
        target_customer: target,
        known_competitors: known,
        process: form.process,
        dry_run: liveReady ? form.dry_run : true,
        dry_run_delay_ms: 420,
      });
    } catch (error) {
      setLocalError(error.message || "The crew could not start.");
    }
  }

  const dryRun = liveReady ? form.dry_run : true;

  return (
    <form className="brief" onSubmit={submit} data-testid="idea-form">
      <div className="brief-head">
        <div>
          <p className="kicker">New brief</p>
          <h2>Tell the crew what you want to start.</h2>
        </div>
        <button type="button" className="text-button" onClick={loadSample} data-testid="load-sample">
          Use the millet example
        </button>
      </div>

      <label>
        Business idea
        <textarea
          value={form.idea}
          onChange={(event) => update("idea", event.target.value)}
          placeholder="Healthy millet meal boxes delivered for lunch"
          rows={3}
          required
          data-testid="field-idea"
        />
      </label>

      <div className="split">
        <label>
          City
          <input
            value={form.city}
            onChange={(event) => update("city", event.target.value)}
            placeholder="Coimbatore"
            required
            data-testid="field-city"
          />
        </label>
        <label>
          Target customer
          <input
            value={form.target_customer}
            onChange={(event) => update("target_customer", event.target.value)}
            placeholder="Office workers, age 25 to 40"
            required
            data-testid="field-customer"
          />
        </label>
      </div>

      <label>
        Known competitors, optional
        <textarea
          value={form.known_competitors}
          onChange={(event) => update("known_competitors", event.target.value)}
          placeholder="Leave blank, or one name per line"
          rows={2}
        />
      </label>

      <fieldset className="process">
        <legend>How the crew runs</legend>
        <div className="segmented" role="group" aria-label="Process">
          <button
            type="button"
            className={form.process === "sequential" ? "is-on" : ""}
            aria-pressed={form.process === "sequential"}
            onClick={() => update("process", "sequential")}
          >
            Sequential
          </button>
          <button
            type="button"
            className={form.process === "hierarchical" ? "is-on" : ""}
            aria-pressed={form.process === "hierarchical"}
            onClick={() => update("process", "hierarchical")}
            data-testid="process-hierarchical"
          >
            Hierarchical
          </button>
        </div>
        <p className="field-help">
          {form.process === "hierarchical"
            ? "A research manager delegates each task and checks that prices have sources."
            : "Market research, then reviews, then strategy, then the report. Each task waits for the one before it."}
        </p>
      </fieldset>

      <label className="check">
        <input
          type="checkbox"
          checked={dryRun}
          disabled={!liveReady || busy}
          onChange={(event) => update("dry_run", event.target.checked)}
          data-testid="dry-run-toggle"
        />
        <span>
          Dry run
          <small>
            {liveReady
              ? "Skip the live search and return an illustrative report shaped to this brief."
              : "No API keys on the server, so this run stays illustrative. Add keys in backend/.env for a live search."}
          </small>
        </span>
      </label>

      {localError ? <p className="form-error">{localError}</p> : null}

      <button className="primary" type="submit" disabled={busy} data-testid="start-crew">
        {busy ? "The crew is working…" : "Start the crew"}
      </button>
    </form>
  );
}
