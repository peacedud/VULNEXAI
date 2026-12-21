// All dimensions use the same isometric projection. The drawing stays sharp at any zoom.
const seq = (n: number) => Array.from({ length: n }, (_, i) => i);
function Plate({ y, index }: { y: number; index: number }) {
  const black = index === 2,
    red = index === 1;
  const edge = red ? "#aa241f" : "#202020";
  const ink = red ? "#ffb3a7" : black ? "#929290" : "#60605d";
  const side = black ? "#080808" : red ? "#d92923" : "#deded9";
  const surface = black ? "#20201f" : red ? "#ef4037" : "#fafaf7";
  const h = black ? 22 : red ? 15 : 14;
  return (
    <g
      transform={`translate(321 ${y})`}
      strokeWidth="1.25"
      stroke={edge}
      strokeLinejoin="round"
    >
      <path d={`M-213 0v${h}L0 ${111 + h}l213 -111V0L0 111Z`} fill={side} />
      <path
        d={`M0 111v${h}l213 -111V0Z`}
        fill={black ? "#121211" : red ? "#b91f1c" : "#c9c9c4"}
      />
      <g transform="matrix(.71 .37 -.71 .37 0 -111)">
        <rect width="300" height="300" fill={surface} stroke="none" />
        {index === 0 ? (
          <g>
            <path
              d={seq(19)
                .map((i) => `M${15 + i * 15} 0v300M0 ${15 + i * 15}h300`)
                .join("")}
              stroke="#cececa"
              strokeWidth=".8"
            />
            <g fill="#151515" stroke="none">
              <path d="M65 91h42l65 124h-42Z M189 91h42l-55 107-21-40Z" />
              <path fill="#e53935" d="M122 91h51l-25.5 49Z" />
            </g>
            {seq(4).map((i) => (
              <g key={i} transform={`rotate(${90 * i} 150 150)`}>
                <path
                  d="M15 51V15H51M92 15h72M172 15h5m5 0h5"
                  fill="none"
                  stroke="#262625"
                  strokeWidth="1.6"
                />
                <path d="M22 27h10m-5-5v10" stroke="#111" strokeWidth="2" />
                <path
                  d={seq(19)
                    .map((x) => `M${203 + x * 3} 13v${x % 5 ? 4 : 9}`)
                    .join("")}
                  stroke="#525252"
                />
              </g>
            ))}
          </g>
        ) : (
          <g>
            <rect
              x="92"
              y="92"
              width="116"
              height="116"
              fill="none"
              stroke={ink}
            />
            {seq(4).map((i) => (
              <g
                key={i}
                transform={`rotate(${90 * i} 150 150)`}
                stroke={ink}
                fill="none"
              >
                {seq(13).map((n) => {
                  const x = 99 + 8.5 * n,
                    dx = (n - 6) * 7,
                    dy = 12 + ((n * 13 + i * 19) % 24);
                  return (
                    <g key={n}>
                      <path
                        d={`M${x} 92V${50 + Math.abs(dx)}l${dx} -${Math.abs(dx)}V${dy}`}
                        strokeWidth={n % 4 ? 1 : 2}
                      />
                      <circle
                        cx={x + dx}
                        cy={dy}
                        r={n % 3 ? 2.2 : 3.2}
                        fill={n % 2 ? ink : surface}
                      />
                    </g>
                  );
                })}
                <path
                  d="M30 84v-33l16-16V12M15 54V15h21M56 64H44L12 96V144"
                  strokeWidth="1.4"
                />
                <circle cx="27" cy="27" r="6" strokeWidth="2" />
                <path d="M21 27h12m-6-6v12" />
              </g>
            ))}
          </g>
        )}
      </g>
      <path
        d="M-213 0L0-111 213 0 0 111Z"
        fill="none"
        stroke={red ? "#b72320" : black ? "#050505" : "#171717"}
      />
      <g
        transform="matrix(1 .521 0 1 -213 0)"
        fill={black ? "#ccc" : red ? "#ffaba0" : "#202020"}
        stroke="none"
      >
        {seq(black ? 49 : 22).map((n) => (
          <rect
            key={n}
            x={14 + n * (black ? 3.8 : 2.4)}
            width={black ? 1.8 : n % 3 ? 1 : 1.9}
            y={3}
            height={h - 6}
          />
        ))}
        {!black && <path d="M161 5h24v3h-24zm29 0h3v3h-3z" />}
      </g>
      <g
        transform="matrix(1 -.521 0 1 0 111)"
        stroke="none"
        fill={black ? "#eee" : red ? "#ffd6d3" : "#282826"}
      >
        {seq(3).map((n) => (
          <circle
            key={n}
            cx={185 + n * 7}
            cy={h / 2}
            r="1.85"
            fill={black && n === 2 ? "#ff4237" : undefined}
          />
        ))}
        {black ? (
          <>
            {seq(7).map((n) => (
              <rect key={n} x={15 + n * 9} y="7" width="5" height="8" />
            ))}
            <rect
              x="115"
              width="42"
              y="7"
              height="8"
              fill="#111"
              stroke="#999"
            />
          </>
        ) : (
          <path d="M14 5h32v3H14zm36 0h4v3h-4zm7 0h4v3h-4z" />
        )}
      </g>
    </g>
  );
}
export default function Diagram() {
  return (
    <svg
      className="diagram"
      role="img"
      aria-label="Three layers of VULNEX AI. Source input, analysis and evidence report."
      viewBox="0 0 640 558"
      fill="none"
    >
      <defs>
        <pattern width="16" height="16" id="dots" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r=".82" fill="currentColor" opacity=".29" />
        </pattern>
        <pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse">
          <path
            d="M0 5L5 0"
            stroke="currentColor"
            opacity=".45"
            strokeWidth=".8"
          />
        </pattern>
      </defs>
      <path fill="url(#dots)" d="M1 1h638v556H1z" />
      <path
        d="M1 9h16M9 1v16M623 9h16m-8-8v16M1 549h16m-8-8v16M623 549h16m-8-8v16"
        stroke="currentColor"
        strokeWidth="1.3"
      />
      <g
        stroke="currentColor"
        strokeWidth=".85"
        opacity=".38"
        strokeDasharray="4 5"
      >
        <path d="M49 117l532 277M49 394L581 117M321 2v547M108 89v348M534 89v348M90 414l231 120 231-120M66 132L321 0l255 132" />
      </g>
      <path
        d="M108 406l213-111 213 111-213 111Z"
        fill="url(#hatch)"
        transform="translate(0,19)"
      />
      <Plate y={380} index={2} />
      <g stroke="currentColor" strokeDasharray="4 4">
        <path d="M108 152v228M534 152v228M321 270v221M163 184v228M479 184v228" />
      </g>
      <Plate y={261} index={1} />
      <g stroke="currentColor" strokeDasharray="4 4">
        <path d="M321 250v122M163 180v110M479 180v110" />
      </g>
      <Plate y={142} index={0} />
      {[
        [451, 108, 509, 50, 621, "01", "Input"],
        [199, 282, 119, 362, 16, "02", "Analysis"],
        [466, 399, 526, 459, 621, "03", "Report"],
      ].map((a, i) => (
        <g key={i} stroke="currentColor">
          <path
            d={`M${a[0]} ${a[1]}L${a[2]} ${a[3]}H${a[4]}`}
            strokeWidth="1.05"
          />
          <circle
            cx={a[0]}
            cy={a[1]}
            r="4.8"
            fill={i === 1 ? "#161616" : "#ed3933"}
            stroke="#fafaf7"
            strokeWidth="1.2"
          />
          <text
            x={i === 1 ? 16 : 621}
            y={Number(a[3]) - 10}
            textAnchor={i === 1 ? "start" : "end"}
            stroke="none"
            fill="currentColor"
            style={{
              fontFamily: "var(--mono)",
              fontSize: 13,
              letterSpacing: ".025em",
              textTransform: "uppercase",
            }}
          >
            {a[5]} / {a[6]}
          </text>
        </g>
      ))}
    </svg>
  );
}
