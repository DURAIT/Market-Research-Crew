import { STAGES, stageState } from "../stages.js";

export default function StepTracker({ active, phase }) {
  return (
    <ol className="steps" aria-label="Crew stages">
      {STAGES.map((stage) => {
        const state = stageState(stage.id, active, phase);
        return (
          <li key={stage.id} className={`step is-${state}`} data-testid={`step-${stage.id}`}>
            <span className="step-n" aria-hidden="true">
              {state === "done" ? "✓" : stage.n}
            </span>
            <span>
              <span className="step-label">{stage.label}</span>
              <span className="step-hint">{stage.hint}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
