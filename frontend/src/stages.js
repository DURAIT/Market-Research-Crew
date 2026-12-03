export const STAGES = [
  { id: "idea", n: "01", label: "Idea input", hint: "Founder files the brief" },
  { id: "research", n: "02", label: "Research", hint: "Competitors, prices, channels" },
  { id: "reviews", n: "03", label: "Reviews", hint: "What customers complain about" },
  { id: "strategy", n: "04", label: "Strategy", hint: "Gap, price, positioning" },
  { id: "write", n: "05", label: "Write", hint: "Report writer saves report.md" },
  { id: "deliver", n: "06", label: "Deliver", hint: "Read it here, or download" },
];

const ORDER = STAGES.map((stage) => stage.id);

export function stageState(id, active, phase) {
  if (phase === "done") return "done";
  const activeIndex = Math.max(0, ORDER.indexOf(active));
  const index = ORDER.indexOf(id);
  if (index < activeIndex) return "done";
  if (index === activeIndex) return phase === "error" ? "error" : "active";
  return "wait";
}
