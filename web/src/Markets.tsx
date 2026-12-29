import { useState } from "react";
import { Download } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Button,
  Select,
  Table,
  Pending,
  Heading,
  csv,
  download,
  palette,
  qs,
  useData,
} from "./lib";

type Observation = { month: string } & Record<string, string | number | null>;
type Prices = {
  commodity: string;
  options: string[];
  zones: string[];
  series: Observation[];
  source: string;
  license: string;
  credit: string;
};
const month = (key: string) =>
  new Date(key + "-01T00:00:00Z").toLocaleDateString("en-IN", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const rupees = (n: number | null) => (n == null ? "—" : "₹" + n.toFixed(2));
function delta(now: number | null, prior: number | null) {
  if (now == null || !prior) return "—";
  const change = (100 * (now - prior)) / prior;
  return (change > 0 ? "+" : "") + change.toFixed(1) + "%";
}
export default function Markets() {
  const [item, choose] = useState("Rice"),
    [span, setSpan] = useState("12");
  const req = useData<Prices>("markets" + qs({ commodity: item })),
    d = req.data;
  if (!d) return <Pending {...req} />;
  const displayed = d.series.slice(-Number(span)),
    latest = d.series.length - 1;
  const lastMonth = month(d.series[latest].month);
  const value = (zone: string, lag = 0) =>
    (d.series[latest - lag]?.[zone] ?? null) as number | null;
  const prices = d.zones
    .flatMap((z) => (value(z) == null ? [] : [{ zone: z, price: value(z)! }]))
    .sort((a, b) => a.price - b.price);
  const low = prices[0],
    high = prices[prices.length - 1];
  return (
    <>
      <Heading title="India retail prices">
        <Select
          label="Commodity"
          change={choose}
          value={item}
          options={d.options}
        />
        <Select
          label="Price history"
          change={setSpan}
          value={span}
          options={[
            ["6", "6 months"],
            ["12", "12 months"],
            ["0", "All months"],
          ]}
        />
        <Button
          onClick={() =>
            download(
              "india-" + d.commodity + "-prices.csv",
              csv(
                displayed.map((r) => ({
                  ...r,
                  commodity: d.commodity,
                  unit: "INR/kg",
                  source: d.source,
                  license: d.license,
                  credit: d.credit,
                })),
              ),
            )
          }
        >
          <Download />
          Export prices
        </Button>
      </Heading>
      <section className="panel">
        <div className="row flex-wrap gap-3">
          <h2>{d.commodity} · ₹ per kg</h2>
          <span className="badge">WFP retail observations</span>
        </div>
        <p className="note">
          Monthly prices across five regions, separate from store transactions.
          Last observation in {lastMonth}. Missing months appear as gaps.
        </p>
        <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm mt-5">
          {d.zones.map((z, i) => (
            <span key={z} className="flex items-center gap-2">
              <span
                className="size-2.5 rounded-full"
                style={{ backgroundColor: palette[i] }}
              />
              {z}
            </span>
          ))}
        </div>
        <div className="h-72 mt-5">
          <ResponsiveContainer>
            <LineChart
              data={displayed}
              margin={{ top: 8, right: 22, left: 0, bottom: 0 }}
            >
              <CartesianGrid vertical={false} strokeDasharray="4 4" />
              <XAxis
                dataKey="month"
                tickFormatter={month}
                minTickGap={35}
                tickMargin={8}
                fontSize={11}
              />
              <YAxis
                width={50}
                tickFormatter={(v) => "₹" + v}
                fontSize={11}
                domain={["auto", "auto"]}
              />
              <Tooltip
                labelFormatter={(v) => month(String(v))}
                formatter={(v) => rupees(Number(v))}
              />
              {d.zones.map((z, i) => (
                <Line
                  key={z}
                  dataKey={z}
                  type="linear"
                  stroke={palette[i]}
                  strokeWidth={2.3}
                  dot={{ r: 2 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
      <section className="panel flush">
        <div className="inset">
          <h2>Regional comparison · {lastMonth}</h2>
          {prices.length > 1 && (
            <p className="note">
              {high.zone} was {rupees(high.price - low.price)} per kg above{" "}
              {low.zone}, the lowest recorded price.
            </p>
          )}
        </div>
        <Table
          heads={[
            "Region",
            "Price per kg",
            "Previous month",
            "Monthly change",
            "Annual change",
          ]}
          rows={d.zones.map((z, i) => [
            <span className="flex items-center gap-2">
              <span
                className="size-2.5 rounded-full"
                style={{ backgroundColor: palette[i] }}
              />
              {z}
            </span>,
            rupees(value(z)),
            rupees(value(z, 1)),
            delta(value(z), value(z, 1)),
            delta(value(z), value(z, 12)),
          ])}
        />
      </section>
      <p className="text-sm text-muted">
        {d.credit}{" "}
        <a
          className="underline"
          href={d.source}
          target="_blank"
          rel="noreferrer"
        >
          Source data
        </a>{" "}
        ·{" "}
        <a
          className="underline"
          href={d.license}
          target="_blank"
          rel="noreferrer"
        >
          CC BY 3.0 IGO
        </a>
      </p>
    </>
  );
}
