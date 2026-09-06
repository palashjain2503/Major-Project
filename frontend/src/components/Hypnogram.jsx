const STAGE_ORDER = ["Wake", "REM", "N1", "N2", "N3"];
const STAGE_COLOR = {
  Wake: "#ff9d66",
  REM: "#7b61ff",
  N1: "#ffc77d",
  N2: "#5aa9e6",
  N3: "#3b8c74"
};

const VIEW_WIDTH = 900;
const VIEW_HEIGHT = 220;
const PADDING_LEFT = 56;
const PADDING_BOTTOM = 26;
const PADDING_TOP = 10;

function formatClock(totalSeconds) {
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  return `${hours}h${minutes.toString().padStart(2, "0")}m`;
}

/**
 * Stepped hypnogram chart. Accepts either `segments` (array of
 * {start_sec, end_sec, stage}) or a flat `stages` array of per-epoch
 * labels (with `epochSeconds`, default 30s per label).
 */
export default function Hypnogram({ segments, stages, epochSeconds = 30, height = VIEW_HEIGHT }) {
  const resolvedSegments =
    segments && segments.length
      ? segments
      : stages && stages.length
        ? stages.reduce((acc, stage, index) => {
            const start = index * epochSeconds;
            const end = start + epochSeconds;
            const last = acc[acc.length - 1];
            if (last && last.stage === stage) {
              last.end_sec = end;
            } else {
              acc.push({ start_sec: start, end_sec: end, stage: String(stage) });
            }
            return acc;
          }, [])
        : [];

  if (!resolvedSegments.length) {
    return (
      <div className="chart-empty">
        Upload and analyze an EDF file, or open a past session, to see the hypnogram here.
      </div>
    );
  }

  const totalSeconds = resolvedSegments[resolvedSegments.length - 1].end_sec;
  const plotWidth = VIEW_WIDTH - PADDING_LEFT - 10;
  const plotHeight = height - PADDING_TOP - PADDING_BOTTOM;
  const rowHeight = plotHeight / STAGE_ORDER.length;

  const xFor = (seconds) => PADDING_LEFT + (seconds / totalSeconds) * plotWidth;
  const yFor = (stage) => {
    const index = STAGE_ORDER.indexOf(stage);
    const safeIndex = index === -1 ? STAGE_ORDER.length - 1 : index;
    return PADDING_TOP + safeIndex * rowHeight + rowHeight / 2;
  };

  let path = "";
  resolvedSegments.forEach((segment, index) => {
    const y = yFor(segment.stage);
    const xStart = xFor(segment.start_sec);
    const xEnd = xFor(segment.end_sec);
    if (index === 0) {
      path += `M ${xStart} ${y} L ${xEnd} ${y}`;
    } else {
      path += ` L ${xStart} ${y} L ${xEnd} ${y}`;
    }
  });

  const xTickCount = 6;
  const xTicks = Array.from({ length: xTickCount + 1 }, (_, i) => (totalSeconds / xTickCount) * i);

  return (
    <svg
      className="chart-svg"
      viewBox={`0 0 ${VIEW_WIDTH} ${height}`}
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="Sleep stage hypnogram"
    >
      {STAGE_ORDER.map((stage, index) => (
        <g key={stage}>
          <line
            x1={PADDING_LEFT}
            x2={VIEW_WIDTH - 10}
            y1={PADDING_TOP + index * rowHeight + rowHeight / 2}
            y2={PADDING_TOP + index * rowHeight + rowHeight / 2}
            stroke="rgba(18,44,56,0.08)"
            strokeWidth="1"
          />
          <text
            x={PADDING_LEFT - 10}
            y={PADDING_TOP + index * rowHeight + rowHeight / 2}
            textAnchor="end"
            dominantBaseline="middle"
            fontSize="11"
            fill="var(--muted, #6e675f)"
          >
            {stage}
          </text>
        </g>
      ))}

      {xTicks.map((seconds) => (
        <text
          key={seconds}
          x={xFor(seconds)}
          y={height - 6}
          textAnchor="middle"
          fontSize="10"
          fill="var(--muted, #6e675f)"
        >
          {formatClock(seconds)}
        </text>
      ))}

      <path d={path} fill="none" stroke="#122c38" strokeWidth="2" strokeLinejoin="round" />

      {resolvedSegments.map((segment, index) => (
        <rect
          key={index}
          x={xFor(segment.start_sec)}
          y={yFor(segment.stage) - 3}
          width={Math.max(0.5, xFor(segment.end_sec) - xFor(segment.start_sec))}
          height={6}
          fill={STAGE_COLOR[segment.stage] || "#94a3b8"}
          opacity={0.85}
        />
      ))}
    </svg>
  );
}
