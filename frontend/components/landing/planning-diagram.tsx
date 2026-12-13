function Layer({ number, label }: { number: number; label: string }) {
  // Keep the original projection and registration marks separate from the moving group.
  return (
    <g transform={`translate(260 ${20 + number * 100})`} strokeLinejoin="round">
      <g className="diagram-layer" data-layer={number}>
        <path d="M-176 0v10L0 102l176-92V0L0 92Z" className="layer-edge" />
        <path d="M0 92v10" />
        <path d="M-176 0 0-92 176 0 0 92Z" className="layer-plane" />
        <g transform="matrix(1 .523 -1 .523 0 -92)">
          <path d="M44 0v176M88 0v176M132 0v176M0 44h176M0 88h176M0 132h176" opacity=".42" />
          <path d="M88 44h44v44H88Z" stroke="var(--mark)" className="layer-cell" />
        </g>
        <path d="M-202 0h26" strokeDasharray="3 4" />
        <circle cx="-176" r="3.5" fill="var(--bg)" />
        <text x="-236" y="5" fill="var(--accent-text)" stroke="none">0{number}</text>
        <g className="layer-note">
          <path d="M134 -22 153 -41H244" stroke="var(--accent)" />
          <circle cx="134" cy="-22" r="3" fill="var(--mark)" stroke="none" />
          <text x="244" y="-48" textAnchor="end" fill="var(--accent-text)" stroke="none">{label}</text>
        </g>
      </g>
    </g>
  );
}

export function PlanningDiagram() {
  return (
    <figure className="planning-diagram">
      <svg viewBox="0 0 520 450" fill="none" aria-hidden="true">
        <path d="M84 120v200M436 120v200" stroke="currentColor" strokeDasharray="3 5" />
        <Layer number={3} label="Order plan" />
        <Layer number={2} label="Demand range" />
        <Layer number={1} label="Stock records" />
        <path d="M260 212v210" stroke="currentColor" strokeDasharray="3 5" />
        <path d="M304 143v200" stroke="var(--mark)" strokeDasharray="3 5" />
        <g className="layer-connections" stroke="var(--mark)" strokeWidth="2">
          <path d="M304 143v100" pathLength="1" />
          <path d="M304 243v100" pathLength="1" />
        </g>
      </svg>
      <figcaption className="eyebrow"><span>Fig. 02</span> Interactive demo planned</figcaption>
    </figure>
  );
}
