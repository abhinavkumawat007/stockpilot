// Decorative isometric parcels. The illustration is independent of business data.
const layers = [
  [[0, 0]],
  [[0, 1], [1, 0]],
  [[0, 2], [2, 0]],
  [[1, 2], [2, 1]],
  [[2, 2]],
];

function Parcel({ highlighted = false }: { highlighted?: boolean }) {
  const fill = (face: string) => `url(#${highlighted ? "lit" : "box"}-${face})`;
  return (
    <g id={highlighted ? "selected-parcel" : undefined} strokeLinejoin="round" strokeWidth=".95" stroke={highlighted ? "#ffbd7b" : "#585656"}>
      <path fill={fill("left")} d="M-74 39 0 78V161L-74 122Z" />
      <path fill={fill("right")} d="M74 39 0 78V161L74 122Z" />
      <path fill={fill("top")} d="M0 0 74 39 0 78-74 39Z" />
      <g stroke="none" fill={highlighted ? "#762807" : "#aeaaa6"}>
        <path opacity=".21" d="M-46 24 28 63V80l4-1 4-5 4 1 5-3V54L-29 15Z" />
        <path opacity=".25" d="M-37 19.5 37 58.5v22" fill="none" stroke="currentColor" />
        <g transform="matrix(1 .527 0 1 -64 91)" opacity={highlighted ? ".8" : ".58"}>
          {[0, 3, 5, 9, 11, 14, 18, 20, 23].map((x, i) => (
            <rect key={x} x={x} width={i % 3 ? 1 : 2} height={i % 4 ? 12 : 14} />
          ))}
          <path d="M0 17h19v1H0z" />
        </g>
        <g transform="matrix(1 -.527 0 1 47 116)" opacity=".65">
          <path d="M0 0h16v1.8H0zM3-2v-8H0l4-5 4 5H5v8zm8 0v-8H8l4-5 4 5h-3v8z" />
        </g>
      </g>
      <path d="M-73 39 0 78 73 39M0 78v82" stroke={highlighted ? "#ffdc9a" : "#858282"} opacity=".75" fill="none" />
    </g>
  );
}

export function InventoryArt() {
  return (
    <svg className="inventory-art" viewBox="0 0 620 530" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="box-top" x2=".85" y2="1">
          <stop stopColor="#525152" /><stop offset="1" stopColor="#282828" />
        </linearGradient>
        <linearGradient id="box-left" x2=".85" y2=".25">
          <stop stopColor="#333333" /><stop offset="1" stopColor="#202020" />
        </linearGradient>
        <linearGradient id="box-right" x2="1" y2=".5">
          <stop stopColor="#191919" /><stop offset="1" stopColor="#111112" />
        </linearGradient>
        <linearGradient id="lit-top" x2="1" y2=".4">
          <stop stopColor="#ff9655" /><stop offset="1" stopColor="#ffcd88" />
        </linearGradient>
        <linearGradient id="lit-left" x2=".2" y2="1">
          <stop stopColor="#ff9a57" /><stop offset="1" stopColor="#fb6028" />
        </linearGradient>
        <linearGradient id="lit-right" x2="1" y2=".5">
          <stop stopColor="#f55a23" /><stop offset="1" stopColor="#bd360e" />
        </linearGradient>
        <radialGradient id="glow">
          <stop stopColor="#ff722f" stopOpacity=".55" /><stop offset="1" stopColor="#ff722f" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="fade">
          <stop offset=".55" stopColor="white" /><stop offset="1" stopColor="white" stopOpacity="0" />
        </radialGradient>
        <pattern id="lattice" width="160" height="84" patternUnits="userSpaceOnUse" x="70" y="19">
          <path d="M0 0 160 84M160 0 0 84" stroke="currentColor" strokeWidth=".8" />
          <circle cx="80" cy="42" r="2" fill="currentColor" />
        </pattern>
        <pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">
          <circle r="1" cx="7" cy="7" fill="currentColor" />
        </pattern>
        <mask id="fade-out"><ellipse cx="310" cy="266" rx="320" ry="265" fill="url(#fade)" /></mask>
        <filter id="grain">
          <feTurbulence type="fractalNoise" baseFrequency=".74" numOctaves="3" stitchTiles="stitch" />
        </filter>
      </defs>
      <g mask="url(#fade-out)" fill="none">
        <rect width="620" height="530" fill="url(#dots)" opacity=".22" />
        <rect width="620" height="530" fill="url(#lattice)" opacity=".24" />
        <path d="M310 0v530M70 0v530M550 0v530M0 145h620M0 397h620"
          opacity=".2" stroke="currentColor" strokeDasharray="3 5" />
        <ellipse cx="310" cy="390" rx="270" ry="130" fill="#000" opacity=".27" />
      </g>
      <g className="parcel-links" fill="none" stroke="var(--accent)" strokeWidth="1.35">
        <path d="M25 335 91 370 189 319M421 173 502 130 583 173M420 401 501 444 589 398" strokeDasharray="4 4" />
        {[[25,335], [502,130], [501,444], [589,398]].map(([x, y]) => (
          <g key={x} transform={`translate(${x} ${y})`}>
            <circle r="7" fill="var(--bg)" /><circle r="2" fill="var(--accent)" />
          </g>
        ))}
      </g>
      {layers.map((row, depth) => (
        <g key={depth} className="parcel-layer" style={{ animationDelay: `${80 + depth * 60}ms` }}>
          {row.map(([x, y]) => (
            <g key={x} transform={`translate(${310 + (x-y) * 80} ${154 + (x+y) * 42})`}>
              <Parcel />
            </g>
          ))}
        </g>
      ))}
      <g className="parcel-light" fill="url(#glow)">
        <ellipse cx="310" cy="210" rx="190" ry="146" />
        <ellipse cx="310" cy="274" rx="96" ry="46" opacity=".48" />
      </g>
      <g className="parcel-projection" stroke="var(--accent)" fill="none" strokeDasharray="4 5">
        <path d="M230 164v112l80 42 80-42V164M310 199v119" />
      </g>
      <g className="parcel-lift">
        <g className="parcel-float">
          <g transform="translate(310 38) scale(1.14)">
            <Parcel highlighted />
          </g>
        </g>
      </g>
      <g className="parcel-brackets" fill="none" stroke="var(--accent)">
        <path d="M195 91V72h19m192 0h19v19M195 179v19h19m192 0h19v-19" strokeWidth="1.6" />
        <path d="M190 135h10m220 0h10M310 15v10" />
      </g>
      <rect width="620" height="530" filter="url(#grain)" opacity=".08" mask="url(#fade-out)" />
    </svg>
  );
}
