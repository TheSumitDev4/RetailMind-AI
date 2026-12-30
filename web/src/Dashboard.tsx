import { tour } from "./snapshot";
import { useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  CalendarDays,
  ChevronDown,
  Store,
  Download,
  IndianRupee,
  ShoppingCart,
  DollarSign,
  Package,
  ChartNoAxesCombined,
  ArrowRight,
  Lightbulb,
} from "lucide-react";
import {
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  type PageProps,
  Button,
  Select,
  Heading,
  Modal,
  Pending,
  Empty,
  Table,
  qs,
  useData,
  money,
  fmt,
  number,
  shift,
  csv,
  download,
  palette,
  currency,
} from "./lib";

type Key = "revenue" | "profit" | "orders" | "inventory";
type Stats = Record<Key, number>;
type Day = Stats & { day: string };
type Group = {
  name: string;
  category?: string;
  sku?: string;
  units: number;
  profit: number;
  revenue: number;
  orders: number;
};
type Overview = {
  series: Day[];
  previous: Day[];
  total: Stats;
  prior: Stats;
  stores: Group[];
  categories: Group[];
  products: Group[];
};
const metrics = [
  ["revenue", "Total revenue", IndianRupee, "#7153ec", "#efeaff"],
  ["profit", "Gross profit", ChartNoAxesCombined, "#0bb487", "#def8ee"],
  ["orders", "Total orders", ShoppingCart, "#398af6", "#e5f1ff"],
  ["inventory", "Inventory value", Package, "#f59130", "#fff0dc"],
] as const;
function Kpis({ data }: { data: Overview }) {
  return (
    <div className="kpis">
      {metrics.map(([k, label, Icon, color, bg]) => {
        const diff =
          data.prior[k] && data.total[k] != null
            ? ((data.total[k] - data.prior[k]) / Math.abs(data.prior[k])) * 100
            : null;
        const Arrow = diff != null && diff < 0 ? ArrowDownRight : ArrowUpRight;
        const spark = data.series.reduce((arr: number[], d, i) => {
          if (d[k] != null) {
            const step = Math.ceil(data.series.length / 15);
            const idx = Math.floor(i / step);
            arr[idx] =
              (arr[idx] || 0) +
              d[k] / Math.min(step, data.series.length - idx * step);
          }
          return arr;
        }, []);
        return (
          <article className="panel kpi" key={k}>
            <div className="flex gap-2.5 items-center text-[#50596e] font-medium">
              <span className="tile" style={{ background: bg, color }}>
                {k === "revenue" && currency !== "INR" ? (
                  <DollarSign size={18} />
                ) : (
                  <Icon size={18} strokeWidth={2.15} />
                )}
              </span>
              {label}
            </div>
            <div className="amount">
              {k === "orders" ? number(data.total[k]) : money(data.total[k])}
            </div>
            <div className="flex gap-2 items-center text-xs text-muted">
              {diff == null ? (
                "No comparison"
              ) : (
                <>
                  <span className={"delta " + (diff < 0 ? "negative" : "")}>
                    <Arrow size={14} strokeWidth={2.5} />
                    {Math.abs(diff).toFixed(1)}%
                  </span>
                  <span>vs previous</span>
                </>
              )}
            </div>
            <div className="spark" aria-hidden>
              <ResponsiveContainer>
                <AreaChart
                  data={spark.map((y) => ({ y }))}
                  margin={{ left: 0, top: 3, right: 0, bottom: 0 }}
                >
                  <defs>
                    <linearGradient id={k} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={color} stopOpacity={0.23} />
                      <stop
                        offset="100%"
                        stopColor={color}
                        stopOpacity={0.01}
                      />
                    </linearGradient>
                  </defs>
                  <YAxis hide domain={["dataMin", "dataMax"]} />
                  <Area
                    type="monotone"
                    dataKey="y"
                    stroke={color}
                    strokeWidth={1.9}
                    fill={"url(#" + k + ")"}
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </article>
        );
      })}
    </div>
  );
}
function Trend({ data }: { data: Overview }) {
  const [period, setPeriod] = useState("Daily");
  const [compare, setCompare] = useState(true);
  const step = period === "Daily" ? 1 : 7;
  const rows = data.series
    .filter((_, i) => i % step === 0)
    .map((d, i) => ({
      name: fmt(d.day),
      revenue: data.series
        .slice(i * step, i * step + step)
        .reduce((s, r) => s + r.revenue, 0),
      prior: data.previous
        .slice(i * step, i * step + step)
        .reduce((s, r) => s + r.revenue, 0),
    }));
  return (
    <article className="panel trend">
      <div className="row">
        <h2>Revenue trend</h2>
        <Select
          label="Granularity"
          value={period}
          change={setPeriod}
          options={["Daily", "Weekly"]}
        />
      </div>
      <div className="legend flex gap-5 items-center text-xs mt-3 mb-5">
        <span>
          <i />
          Current period
        </span>
        <button
          className={compare ? "" : "opacity-50 line-through"}
          aria-pressed={compare}
          onClick={() => setCompare(!compare)}
        >
          <i />
          Previous period
        </button>
      </div>
      <div className="plot">
        <ResponsiveContainer>
          <AreaChart
            data={rows}
            margin={{ left: -3, top: 6, right: 17, bottom: 0 }}
          >
            <defs>
              <linearGradient id="trend" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#8056ff" stopOpacity={0.23} />
                <stop offset="100%" stopColor="#8056ff" stopOpacity={0.012} />
              </linearGradient>
            </defs>
            <CartesianGrid
              vertical={false}
              stroke="#e8eaf1"
              strokeDasharray="4 4"
            />
            <XAxis
              tickLine={false}
              axisLine={false}
              dataKey="name"
              tickMargin={12}
              minTickGap={24}
              height={34}
              interval="preserveStartEnd"
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              tickMargin={10}
              width={56}
              tickFormatter={(v) => money(v, true)}
            />
            <Tooltip
              contentStyle={{ borderRadius: 10, borderColor: "#e6e6ef" }}
              formatter={(v) => money(Number(v))}
            />
            {compare && (
              <Area
                type="monotone"
                name="Previous period"
                dataKey="prior"
                stroke="#b4b6ca"
                strokeWidth={2}
                strokeDasharray="5 5"
                fill="none"
                isAnimationActive={false}
                dot={rows.length === 1}
              />
            )}
            <Area
              type="monotone"
              name="Current period"
              dataKey="revenue"
              stroke="#7048f6"
              strokeWidth={2.8}
              fill="url(#trend)"
              activeDot={{ r: 5 }}
              dot={rows.length === 1}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
function Mix({
  data,
  onSelect,
}: {
  data: Overview;
  onSelect: (s: string) => void;
}) {
  const [hover, set] = useState(-1);
  const list = data.categories;
  const slice = list[hover];
  return (
    <article className="panel mix">
      <h2>Sales by category</h2>
      <div className="mixBody">
        <div className="donut">
          <ResponsiveContainer>
            <PieChart>
              <Pie
                data={list}
                dataKey="revenue"
                nameKey="name"
                innerRadius="72%"
                outerRadius="97%"
                paddingAngle={1.6}
                stroke="none"
                startAngle={90}
                endAngle={-270}
                cornerRadius={3}
                isAnimationActive={false}
                onMouseEnter={(_, i) => set(i)}
                onMouseLeave={() => set(-1)}
                onClick={(d) => onSelect(d.name || "")}
                className="cursor-pointer"
              >
                {list.map((c, i) => (
                  <Cell
                    key={c.name}
                    fill={palette[i % palette.length]}
                    opacity={!slice || i === hover ? 1 : 0.45}
                  />
                ))}
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="center">
            <small>{slice?.name || "Total sales"}</small>
            <strong>{money(slice?.revenue ?? data.total.revenue, true)}</strong>
          </div>
        </div>
        <div className="categories">
          {list.map((c, i) => (
            <button
              key={c.name}
              onMouseEnter={() => set(i)}
              onMouseLeave={() => set(-1)}
              onClick={() => onSelect(c.name)}
            >
              <i style={{ background: palette[i % palette.length] }} />
              {c.name}
              <b>{((100 * c.revenue) / data.total.revenue).toFixed(1)}%</b>
            </button>
          ))}
        </div>
      </div>
    </article>
  );
}
function ProductIcon({ sku }: { sku?: string }) {
  const art: Record<string, React.ReactNode> = {
    "RM-1001": (
      <>
        <path
          d="M7 24V16a11 11 0 0 1 22 0v8"
          fill="none"
          stroke="#343842"
          strokeWidth="3.4"
        />
        <g fill="#222530" stroke="#555966" strokeWidth="1.5">
          <rect
            x="5"
            y="17"
            width="8"
            height="13"
            rx="4"
            transform="rotate(-13 9 24)"
          />
          <rect
            x="23"
            y="17"
            width="8"
            height="13"
            rx="4"
            transform="rotate(13 27 24)"
          />
        </g>
      </>
    ),
    "RM-1002": (
      <g transform="rotate(18 18 18)">
        <rect x="12" y="1" width="12" height="34" rx="4" fill="#403f45" />
        <rect
          x="8"
          y="8"
          width="20"
          height="20"
          rx="6"
          stroke="#76777d"
          strokeWidth="2"
          fill="#12161b"
        />
        <circle cx="18" cy="18" r="6" stroke="#fa6851" strokeWidth="2" />
        <circle cx="18" cy="18" r="3" stroke="#90da60" strokeWidth="1.6" />
      </g>
    ),
    "RM-1005": (
      <>
        <path
          fill="#ced1d8"
          stroke="#a0a7b0"
          d="M3 15l4-4q5 7 11 1l8 7 7 3v4H3Z"
        />
        <path stroke="#fff" strokeWidth="3" d="M3 25h30m-15-9 3-2m0 5 3-2" />
        <path stroke="#344569" strokeWidth="2" d="M7 18l6 3 6-2" fill="none" />
      </>
    ),
    "RM-1006": (
      <path
        fill="#8d94a2"
        d="M13 10Q11 1 18 2T23 10L30 13 35 27 29 29 26 19 26 33H10V19L7 29 1 27 6 13Z"
      />
    ),
    "RM-1003": (
      <g transform="rotate(-18 18 18)">
        <rect x="10" y="4" width="16" height="28" rx="6" fill="#333846" />
        <rect x="15" y="15" width="6" height="6" fill="#ec6839" />
      </g>
    ),
  };
  return (
    <span className="thumb">
      {sku && art[sku] ? (
        <svg viewBox="0 0 36 36">{art[sku]}</svg>
      ) : (
        <Package size={17} />
      )}
    </span>
  );
}
export default function Dashboard({ cat }: PageProps) {
  const [end, setEnd] = useState(cat.last),
    [start, setStart] = useState(cat.last ? shift(cat.last, -29) : ""),
    [store, setStore] = useState(""),
    [modal, open] = useState(""),
    [category, choose] = useState("");
  const request = useData<Overview>(
    end ? "dashboard" + qs({ start, end, store }) : "",
  );
  const d = request.data;
  if (!cat.last)
    return (
      <article className="panel">
        <Empty>
          No sales yet. Import transactions to populate your dashboard.
        </Empty>
      </article>
    );
  const groups = (all = false) => (
    <Table
      heads={[
        "Product",
        "Category",
        "Units sold",
        "Revenue",
        ...(all ? ["Gross profit"] : []),
      ]}
      rows={(all
        ? d!.products.filter((p) => !category || p.category === category)
        : d!.products.slice(0, 5)
      ).map((p) => [
        <span className="flex gap-3 items-center font-medium">
          <ProductIcon sku={p.sku} />
          {p.name}
        </span>,
        p.category,
        number(p.units),
        money(p.revenue),
        ...(all ? [money(p.profit)] : []),
      ])}
    />
  );
  const view = (c = "") => {
    choose(c);
    open("Products");
  };
  return (
    <>
      <Heading title="Executive dashboard">
        <Select
          label="Store"
          icon={<Store size={16} />}
          value={store}
          change={setStore}
          options={[["", "All stores"], ...cat.stores]}
        />
        <Button variant="outline" onClick={() => open("Date range")}>
          <CalendarDays />
          {fmt(start, start.slice(0, 4) !== end.slice(0, 4))} – {fmt(end, true)}
          <ChevronDown />
        </Button>
        <Button
          aria-label="Export"
          disabled={!d?.total.orders}
          onClick={() => open("Export report")}
        >
          <Download />
          <span className="export">Export</span>
        </Button>
      </Heading>
      {!d ? (
        <Pending {...request} />
      ) : !d.total.orders ? (
        <div className="panel">
          <Empty>
            No sales in this period. Choose a different date range or store.
          </Empty>
        </div>
      ) : (
        <>
          <Kpis data={d} />
          <div className="pair">
            <Trend data={d} />
            <Mix data={d} onSelect={view} />
          </div>
          <div className="pair">
            <article className="panel flush">
              <div className="row inset">
                <h2>Top products</h2>
                <Button variant="link" size="bare" onClick={() => view()}>
                  View all <ArrowRight />
                </Button>
              </div>
              {groups()}
            </article>
            <article className="panel">
              <h2>Store performance</h2>
              <div className="mt-6 space-y-5">
                {d.stores.map((s) => (
                  <button
                    className="block w-full group"
                    key={s.name}
                    onClick={() => setStore(store ? "" : s.name)}
                    title={store ? "Show all stores" : "Filter by " + s.name}
                  >
                    <div className="row mb-2">
                      <span className="group-hover:text-primary">{s.name}</span>
                      <b>{money(s.revenue)}</b>
                    </div>
                    <div className="track">
                      <div
                        style={{
                          width: (100 * s.revenue) / d.stores[0].revenue + "%",
                        }}
                      />
                    </div>
                  </button>
                ))}
              </div>
            </article>
          </div>
          <aside className="panel flex gap-3 items-center">
            <Lightbulb size={20} className="text-primary shrink-0" />
            <span>
              <b>{d.products[0].name}</b> led sales with{" "}
              {number(d.products[0].units)} units and{" "}
              {money(d.products[0].revenue)} in revenue. {d.categories[0].name}{" "}
              contributed{" "}
              {number((100 * d.categories[0].revenue) / d.total.revenue)}% of
              sales. Gross margin was{" "}
              {number((d.total.profit * 100) / d.total.revenue)}%.
            </span>
          </aside>
        </>
      )}
      {modal && (
        <Modal title={modal} close={() => open("")}>
          {modal === "Date range" ? (
            <form
              className="grid gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                setStart(String(f.get("start")));
                setEnd(String(f.get("end")));
                open("");
              }}
            >
              <div className="flex flex-wrap gap-2">
                {[7, 30, 90, 365].map((n) => (
                  <Button
                    key={n}
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setEnd(cat.last);
                      setStart(shift(cat.last, 1 - n));
                      open("");
                    }}
                  >
                    Last {n} days
                  </Button>
                ))}
              </div>
              {!tour && (
                <>
                  {" "}
                  <label>
                    From
                    <input
                      required
                      type="date"
                      defaultValue={start}
                      name="start"
                      max={cat.last}
                    />
                  </label>
                  <label>
                    Through
                    <input
                      required
                      type="date"
                      defaultValue={end}
                      name="end"
                      max={cat.last}
                    />
                  </label>
                  <Button>Apply dates</Button>
                </>
              )}
            </form>
          ) : modal === "Products" ? (
            <>
              <Select
                label="Category"
                value={category}
                change={choose}
                options={[
                  ["", "All categories"],
                  ...(d?.categories || []).map((c) => c.name),
                ]}
              />
              {d && groups(true)}
            </>
          ) : (
            d && (
              <div className="grid gap-3">
                {(["series", "products", "categories", "stores"] as const).map(
                  (k) => (
                    <Button
                      key={k}
                      variant="outline"
                      onClick={() => {
                        download(
                          [store || "all", start, end, k].join("-") + ".csv",
                          csv(d[k]),
                        );
                        open("");
                      }}
                    >
                      <Download />
                      {k === "series"
                        ? "Daily metrics"
                        : k[0].toUpperCase() + k.slice(1)}{" "}
                      CSV
                    </Button>
                  ),
                )}
              </div>
            )
          )}
        </Modal>
      )}
    </>
  );
}
