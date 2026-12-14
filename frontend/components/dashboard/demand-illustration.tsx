// A parcel on a scanning plate. No simulated points, measurements or trend line.
export function DemandIllustration() {
  return (
    <svg className="demand-illustration" viewBox="0 0 292 128" fill="none" strokeLinejoin="round" aria-hidden>
      <g stroke="var(--border-strong)">
        <path d="m18 66 100 53m-63-81 143 76m76-48-100 53m63-81L94 114" strokeDasharray="3 4" />
        <path d="M146 56 206 88 146 120 86 88Z" fill="var(--elevated)" />
        <path d="M86 88v6l60 32 60-32v-6l-60 32Z" fill="var(--surface)" />
        <path d="M146 120v6m-46-38 46 24 46-24-46-24Z" />
      </g>
      <g stroke="var(--accent)">
        <path d="M15 91h40l28-15h23m80-30h24l27-14h40" strokeDasharray="3 4" />
        <path d="M205 91v3l-13 7m-55 20 9 5 9-5M89 95l12 6" />
        <circle cx="13" cy="91" r="2" /><circle cx="279" cy="32" r="2" />
      </g>
      <g stroke="var(--mark)" strokeWidth="1.5">
        <path d="M102 30V17h13m62 0h13v13M102 72v13h13m62 0h13V72" />
        <path fill="var(--ember)" d="m114 39 32 17v36l-32-17Z" />
        <path fill="var(--accent)" d="m178 39-32 17v36l32-17Z" />
        <path fill="var(--amber)" d="m114 39 32-17 32 17-32 17Z" />
      </g>
      <path fill="var(--primary-ink)" opacity=".28" d="m126 32 32 17v10l3-3 2 1 3-2V45l-32-17Z" />
      <path stroke="var(--amber)" d="m114 39 32 17 32-17m-32 17v36" />
      <path stroke="var(--primary-ink)" opacity=".72" d="M120 61v9m2-8v8m3-6v9m2-8v8m2-7v9m3-7v8" />
    </svg>
  );
}
