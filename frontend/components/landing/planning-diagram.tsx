function Layer({ offset, accent = false }: { offset: number; accent?: boolean }) {
  return (
    <g transform={`translate(260 ${offset})`} strokeLinejoin="round" stroke={accent ? "var(--mark)" : "currentColor"}>
      <path d="M-176 0v10L0 102l176-92V0L0 92Z" fill={accent ? "var(--ember)" : "var(--elevated)"} />
      <path d="M0 92v10" />
      <path d="M-176 0 0-92 176 0 0 92Z" fill={accent ? "var(--accent-soft)" : "var(--surface)"} />
      <g transform="matrix(1 .523 -1 .523 0 -92)" fill="none">
        <path d="M44 0v176M88 0v176M132 0v176M0 44h176M0 88h176M0 132h176" opacity=".42" />
        <path d="M88 44h44v44H88Z" fill={accent ? "var(--mark)" : "none"} stroke="var(--mark)" />
      </g>
      <path d="M-202 0h26" strokeDasharray="3 4" />
      <circle cx="-176" r="3.5" fill="var(--bg)" />
    </g>
  );
}

// Static figure occupies the space reserved for the future interactive walkthrough.
export function PlanningDiagram() {
  return (
    <figure className="planning-diagram">
      <svg viewBox="0 0 520 450" fill="none" aria-hidden="true">
        <Layer offset={320} />
        <Layer offset={220} accent />
        <Layer offset={120} />
        <path d="M84 120v200M436 120v200M260 212v210" stroke="currentColor" strokeDasharray="3 5" />
        <path d="M304 143v200" stroke="var(--mark)" strokeDasharray="3 5" />
        {[120, 220, 320].map((y, index) => (
          <text key={y} x="24" y={y + 5} fill="var(--accent-text)">0{index + 1}</text>
        ))}
      </svg>
      <figcaption className="eyebrow"><span>Fig. 02</span> Interactive demo planned</figcaption>
    </figure>
  );
}
