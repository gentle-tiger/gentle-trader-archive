interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

interface DonutChartProps {
  data: DonutSegment[];
  size?: number;
  strokeWidth?: number;
}

export default function DonutChart({
  data,
  size = 50,
  strokeWidth = 10,
}: DonutChartProps) {
  const total = data.reduce((sum, d) => sum + d.value, 0);
  if (total === 0) return null;

  const viewBox = size * 2;
  const radius = size - strokeWidth / 2;
  const circumference = 2 * Math.PI * radius;

  let cumulativeOffset = 0;

  return (
    <svg
      width={viewBox}
      height={viewBox}
      viewBox={`0 0 ${viewBox} ${viewBox}`}
      className="block"
    >
      {data.map((segment) => {
        const pct = segment.value / total;
        const dashLength = pct * circumference;
        const gapLength = circumference - dashLength;
        // rotate so segments start from 12 o'clock (-90deg), then offset by cumulative
        const rotation = (cumulativeOffset / total) * 360 - 90;
        cumulativeOffset += segment.value;

        return (
          <circle
            key={segment.label}
            cx={size}
            cy={size}
            r={radius}
            fill="none"
            stroke={segment.color}
            strokeWidth={strokeWidth}
            strokeDasharray={`${dashLength} ${gapLength}`}
            strokeLinecap="butt"
            transform={`rotate(${rotation} ${size} ${size})`}
          />
        );
      })}
    </svg>
  );
}
