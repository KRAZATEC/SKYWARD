import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export default function TelemetryChart({ data }) {
  return (
    <div className="mt-5 h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="altitudeFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#31d695" stopOpacity={0.24} />
              <stop offset="95%" stopColor="#31d695" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#ffffff0c" vertical={false} />
          <XAxis dataKey="time" tick={{ fill: "#64716a", fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: "#64716a", fontSize: 10 }} axisLine={false} tickLine={false} width={34} />
          <Tooltip
            contentStyle={{
              background: "#111815",
              border: "1px solid #ffffff18",
              borderRadius: 10,
              color: "#e2e8e4",
              fontSize: 12,
            }}
          />
          <Area
            type="monotone"
            dataKey="altitude"
            name="Altitude (m)"
            stroke="#31d695"
            fill="url(#altitudeFill)"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
