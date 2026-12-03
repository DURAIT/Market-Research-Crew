export async function getHealth() {
  const response = await fetch("/api/health");
  if (!response.ok) throw new Error("The research desk is not responding.");
  return response.json();
}

export async function getCrew() {
  const response = await fetch("/api/crew");
  if (!response.ok) throw new Error("The crew roster is unavailable.");
  return response.json();
}

export async function startRun(body) {
  const response = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(readableError(payload, "The crew could not start."));
  }
  return payload;
}

export function streamRun(id, { onEvent, onDone, onError }) {
  const source = new EventSource(`/api/runs/${id}/events`);
  let finished = false;

  source.addEventListener("progress", (event) => {
    onEvent(JSON.parse(event.data));
  });
  source.addEventListener("done", (event) => {
    finished = true;
    onDone(JSON.parse(event.data));
    source.close();
  });
  source.addEventListener("run-error", (event) => {
    finished = true;
    onError(JSON.parse(event.data));
    source.close();
  });
  source.onerror = () => {
    if (finished) return;
    source.close();
    finished = true;
    fetch(`/api/runs/${id}`)
      .then((response) => response.json())
      .then((body) => {
        if (body.status === "done") onDone(body);
        else if (body.status === "error") onError(body);
        else onError({ error: "The progress stream dropped. Refresh and open the run again." });
      })
      .catch(() => onError({ error: "The progress stream dropped." }));
  };
  return () => {
    finished = true;
    source.close();
  };
}

function readableError(payload, fallback) {
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length) {
    return payload.detail.map((item) => item.msg).filter(Boolean).join(" ");
  }
  return fallback;
}
