// Decorative diagrams share the hero parcel and its 2:1 isometric projection.
export function StockRack() {
  return (
    <svg className="rack-art" viewBox="0 0 420 280" fill="none" aria-hidden="true">
      <defs>
        <g id="rack-carton" stroke="var(--rack-edge)" strokeLinejoin="round">
          <path d="M-28 15 0 0 28 15 0 30Z" fill="var(--rack-top)" />
          <path d="M-28 15 0 30V60L-28 45Z" fill="var(--rack-side)" />
          <path d="M28 15 0 30V60L28 45Z" fill="var(--surface)" />
          <path d="M-16 8.5 12 23.5v7l5-3v-7L-11 6Z" fill="var(--rack-edge)" stroke="none" />
        </g>
        <g id="rack-level" stroke="var(--rack-edge)" strokeLinejoin="round">
          <path d="M102 237 293 136 350 166 159 267Z" fill="var(--rack-top)" />
          <path d="M102 237 159 267 350 166v6L159 273 102 243Z" fill="var(--rack-side)" />
          <path d="M159 267v6" />
        </g>
      </defs>
      <g stroke="currentColor" strokeDasharray="3 5">
        <path d="M22 279 405 77M47 208l134 70M114 9l302 159M202 244l66 35" />
      </g>
      <path d="M102 237V106M293 136V5" stroke="var(--rack-edge)" strokeWidth="4" />
      {[0, 1, 2].map((level) => (
        <g key={level} transform={`translate(0 ${-62 * level})`}>
          <use href="#rack-level" />
          {level < 2 && [0, 1, 2].map((column) => (
            <g key={column} transform={`translate(${162 + column * 64} ${192 - column * 34})`}>
              {level === 1 && column === 1
                ? <use href="#selected-parcel" transform="scale(.38)" />
                : <use href="#rack-carton" />}
            </g>
          ))}
        </g>
      ))}
      <path d="M102 112l57 155m-57-30 57-93" stroke="var(--rack-edge)" strokeWidth="1.5" />
      <path d="M159 277V137M350 175V36M255 225V87" stroke="var(--rack-edge)" strokeWidth="4" />
      <path d="M194 104V93h12m40 0h12v11m0 43v11h-12m-40 0h-12v-11" stroke="var(--mark)" strokeWidth="1.5" />
      <path d="M226 89V58l-24-24h-53" stroke="var(--mark)" />
      <circle cx="149" cy="34" r="2" fill="var(--mark)" />
      <text x="140" y="38" textAnchor="end">On hand</text>
    </svg>
  );
}

export function DemandTrace() {
  return (
    <svg className="trace-art" viewBox="0 0 420 165" fill="none" aria-hidden="true">
      <g stroke="currentColor">
        <path d="M6 49H414M6 90H414M6 131H414M46 14V144M128 14V144M210 14V144M374 14V144" strokeDasharray="2 4" />
        <path d="M6 144H414" />
        <path d="M292 12V144" stroke="var(--secondary)" strokeDasharray="3 4" />
      </g>
      <path d="M6 128C33 127 35 93 55 93S76 113 90 113C124 113 122 60 151 60S178 92 204 92C235 92 233 40 263 40Q279 40 292 57"
        stroke="var(--chart-series)" strokeWidth="2.5" />
      <path d="M292 57Q315 88 338 63T375 23Q395 10 414 35" stroke="var(--chart-comparison)" strokeWidth="2.5" strokeDasharray="6 5" />
      <circle cx="292" cy="57" r="10" fill="var(--chart-series)" opacity=".15" />
      <circle cx="292" cy="57" r="4" fill="var(--chart-series)" />
      <text x="8" y="25">History</text>
      <text x="411" y="121" textAnchor="end">Outlook</text>
    </svg>
  );
}

export function OrderPoint() {
  return (
    <svg className="order-art" viewBox="0 0 420 165" fill="none" aria-hidden="true">
      <defs>
        <pattern id="order-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">
          <path d="M0 0V6" stroke="var(--chart-series)" strokeWidth="2" />
        </pattern>
      </defs>
      <g stroke="currentColor">
        <path d="M6 144H414M6 51H414M6 20H414" strokeDasharray="2 4" />
        {[116, 102, 87, 75, 62, 48, 32, 19, 126, 111, 98, 83].map((height, index) => (
          <rect key={index} x={12 + 34 * index} y={144 - height} width="22" height={height} rx="1"
            fill={index >= 8 ? "url(#order-hatch)" : index === 5 ? "var(--chart-series)" : "var(--rack-side)"}
            stroke={index >= 5 ? "var(--chart-series)" : "var(--rack-edge)"} />
        ))}
      </g>
      <path d="M6 96H414" stroke="var(--chart-series)" strokeDasharray="5 4" />
      <path d="M193 96V49l18-18h54" stroke="var(--chart-series)" />
      <circle cx="193" cy="96" r="4" fill="var(--chart-series)" />
      <text x="263" y="23" textAnchor="end">Reorder point</text>
    </svg>
  );
}

export function ScenarioPaths() {
  return (
    <svg className="scenario-art" viewBox="0 0 420 280" fill="none" aria-hidden="true">
      <defs>
        <g id="route-platform" strokeLinejoin="round">
          <path d="M-58 0V7L0 38 58 7V0" stroke="var(--rack-edge)" fill="var(--rack-side)" />
          <path d="M-58 0 0-31 58 0 0 31Z" fill="var(--rack-top)" stroke="var(--rack-edge)" />
          <path d="M-47 0 0-25 47 0 0 25Z" stroke="var(--rack-edge)" strokeDasharray="3 3" />
        </g>
      </defs>
      <g stroke="currentColor" strokeDasharray="3 6">
        <path d="M8 91 363 279M12 237 390 37M233 31 417 128M228 276 419 175M332 91V231" />
      </g>
      <g strokeWidth="14" stroke="var(--rack-top)" strokeLinejoin="round">
        <path d="M4 242 190 144 332 69M190 144l142 75" />
      </g>
      <path d="M4 242 214 131 332 69" stroke="var(--accent)" strokeWidth="2" />
      <path d="M190 144l142 75" stroke="var(--secondary)" strokeDasharray="5 4" strokeWidth="2" />
      <path d="M116 176l10 2-5 9m7-17 10 2-5 9m98-66 10 2-5 9" stroke="var(--accent)" strokeWidth="2" />
      <path d="M231 173l10-2-5-9" stroke="var(--secondary)" strokeWidth="2" />
      <path d="M167 144l23-12 23 12-23 12Z" fill="var(--surface)" stroke="var(--accent)" strokeWidth="2" />
      <circle cx="190" cy="144" r="4" fill="var(--accent)" />
      <use href="#route-platform" x="332" y="69" />
      <use href="#selected-parcel" transform="translate(332 9) scale(.5)" />
      <use href="#route-platform" x="332" y="219" />
      <use href="#rack-carton" transform="translate(332 159) scale(1.33)" />
      <text x="256" y="61" textAnchor="end">On time</text>
      <text x="255" y="232" textAnchor="end">Delayed</text>
    </svg>
  );
}

export function ParcelConveyor() {
  return (
    <svg className="parcel-conveyor" viewBox="0 -32 680 502" fill="none" aria-hidden="true">
      <defs>
        <g id="conveyor-roller" strokeLinecap="round">
          <path d="M0 0l200 105" stroke="var(--rack-edge)" strokeWidth="14" />
          <path d="M0 2l200 105" stroke="var(--rack-top)" strokeWidth="11" />
          <path d="M0 5l200 105" stroke="var(--rack-side)" strokeWidth="6" />
        </g>
        <pattern id="safety-stripes" width="18" height="20" patternUnits="userSpaceOnUse" patternTransform="skewX(-30)">
          <rect width="8" height="20" fill="var(--mark)" />
        </pattern>
      </defs>
      <g stroke="currentColor" strokeDasharray="4 6">
        <path d="M70 36 680 357M142 454V91M528 443V20M20 235 461 3M341 4V438" />
      </g>
      <path d="M211 452v50h-24v-50m376-197v225h-30V270" stroke="var(--rack-edge)" fill="var(--rack-side)" />
      <path d="M-80 377 680-22V188L120 482Z" fill="var(--bg)" stroke="var(--rack-edge)" strokeWidth="4" />
      {Array.from({ length: 43 }, (_, index) => (
        <use key={index} href="#conveyor-roller" x={680 - index * 18} y={-22 + index * 9.45} />
      ))}
      <g transform="matrix(1 -.525 0 1 0 545)">
        <rect width="690" height="36" fill="var(--rack-side)" stroke="var(--rack-edge)" />
        <path d="M0 4H690M0 31H690" stroke="var(--rack-edge)" />
        <g className="account-stripes" fill="url(#safety-stripes)">
          <rect x="250" y="10" width="96" height="16" />
          <rect x="560" y="10" width="96" height="16" />
        </g>
        {[194, 369, 531, 670].map((x) => <circle key={x} cx={x} cy="18" r="4" stroke="var(--rack-edge)" fill="var(--bg)" />)}
      </g>
      <path d="M197 265 342 190 487 265 342 341Z" fill="var(--scrim)" />
      <use href="#selected-parcel" transform="translate(342 98) scale(1.35)" />
      <path d="M218 167v-28h28m192 0h28v28M218 251v28h28m192 0h28v-28" stroke="var(--mark)" strokeWidth="2" />
      <path d="M460 111 515 56h90" stroke="var(--mark)" />
      <circle cx="460" cy="111" r="3" fill="var(--mark)" />
      <circle cx="605" cy="56" r="3" fill="var(--mark)" />
    </svg>
  );
}
