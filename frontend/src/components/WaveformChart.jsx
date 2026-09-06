const VIEW_WIDTH = 900;
const PADDING = 10;

/**
 * Downsamples `values` (min/max per bucket, to preserve visual spikes)
 * and renders it as a simple SVG line/area chart. Used for the raw EEG
 * amplitude preview - no charting library required.
 */
export default function WaveformChart({ values, height = 160, maxPoints = 400, color = "#5aa9e6" }) {
  if (!values || values.length === 0) {
    return (
      <div className="chart-empty">Upload an EDF file to preview the raw EEG signal here.</div>
    );
  }

  const bucketSize = Math.max(1, Math.floor(values.length / maxPoints));
  const buckets = [];
  for (let i = 0; i < values.length; i += bucketSize) {
    const slice = values.slice(i, i + bucketSize);
    const min = Math.min(...slice);
    const max = Math.max(...slice);
    buckets.push({ min, max });
  }

  const allValues = buckets.flatMap((b) => [b.min, b.max]);
  const dataMin = Math.min(...allValues);
  const dataMax = Math.max(...allValues);
  const range = dataMax - dataMin || 1;

  const plotWidth = VIEW_WIDTH - PADDING * 2;
  const plotHeight = height - PADDING * 2;
  const xStep = plotWidth / Math.max(1, buckets.length - 1);

  const yFor = (value) => PADDING + plotHeight - ((value - dataMin) / range) * plotHeight;

  const topPath = buckets
    .map((bucket, index) => `${index === 0 ? "M" : "L"} ${PADDING + index * xStep} ${yFor(bucket.max)}`)
    .join(" ");
  const bottomPath = buckets
    .map((bucket, index) => {
      const x = PADDING + (buckets.length - 1 - index) * xStep;
      return `L ${x} ${yFor(buckets[buckets.length - 1 - index].min)}`;
    })
    .join(" ");

  return (
    <svg
      className="chart-svg"
      viewBox={`0 0 ${VIEW_WIDTH} ${height}`}
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="Raw EEG signal preview"
    >
      <path d={`${topPath} ${bottomPath} Z`} fill={color} opacity="0.18" stroke="none" />
      <path d={topPath} fill="none" stroke={color} strokeWidth="1.4" />
    </svg>
  );
}
