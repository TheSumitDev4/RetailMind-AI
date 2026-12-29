import { useState } from "react";
import { Download, Store, Settings2 } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from "recharts";
import {
  api,
  Heading,
  Button,
  Table,
  Select,
  Modal,
  Pending,
  Empty,
  fmt,
  qs,
  useData,
  csv,
  download,
  money,
  number,
  palette,
  type PageProps,
} from "./lib";
type Alert = {
  day: string;
  store: string;
  sku: string;
  units: number;
  expected: number;
  score: number;
  signal: string;
  methods: string;
};
type Group = {
  product_id?: string;
  store_id?: string;
  cluster: number;
  label: string;
  avg_demand: number;
  total_revenue: number;
  demand_cv: number;
  zero_demand_pct: number;
};
type Facility = {
  store: string;
  capacity_m3: number;
  occupied_volume_m3: number;
  utilization_pct: number;
  cluster: number;
  capacity_risk: string;
  recommendation: string;
};
type Grouping = { rows: Group[]; score: number | null };
type Reports = {
  end: string;
  alerts: Alert[];
  products: Grouping | null;
  stores: Grouping | null;
  facilities: Facility[];
};
const tabs = [
  "Demand alerts",
  "Product segments",
  "Store segments",
  "Warehouses",
];
export default function Operations({ user, cat }: PageProps) {
  const [tab, setTab] = useState(0),
    [store, setStore] = useState(""),
    [filter, select] = useState(""),
    [edit, open] = useState(false),
    [kind, setKind] = useState("capacity"),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const request = useData<Reports>(
      "operations" + qs({ store: tab < 2 ? store : "" }),
    ),
    d = request.data;
  const alerts = d?.alerts.filter((r) => !filter || r.signal === filter) || [];
  const product = (id: string) =>
    cat.products.find((p) => p.sku === id)?.name || id;
  const groups = tab === 1 ? d?.products : d?.stores;
  const rows = tab === 0 ? alerts : tab === 3 ? d?.facilities : groups?.rows;
  const days = d?.end
    ? Array.from({ length: 14 }, (_, i) =>
        new Date(Date.parse(d.end) - (13 - i) * 86400000)
          .toISOString()
          .slice(0, 10),
      ).map((day) => ({
        day: fmt(day),
        Spikes: alerts.filter((r) => r.day === day && r.signal === "Spike")
          .length,
        Drops: alerts.filter((r) => r.day === day && r.signal === "Drop")
          .length,
      }))
    : [];
  const save = async (form: FormData) => {
    wait(true);
    fail("");
    try {
      await api(
        "operations/size",
        { kind, code: form.get("code"), litres: Number(form.get("litres")) },
        "PUT",
      );
      open(false);
      request.reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  };
  return (
    <>
      <Heading title="Operations">
        {tab < 2 && (
          <Select
            icon={<Store size={16} />}
            label="Store"
            value={store}
            change={setStore}
            options={[["", "All stores"], ...cat.stores]}
          />
        )}
        {tab === 3 && user.role === "admin" && (
          <Button
            variant="outline"
            disabled={!cat.stores.length}
            onClick={() => {
              fail("");
              open(true);
            }}
          >
            <Settings2 />
            Set dimensions
          </Button>
        )}
        <Button
          disabled={!rows?.length}
          onClick={() => download(tabs[tab] + ".csv", csv(rows!))}
        >
          <Download />
          Export
        </Button>
      </Heading>
      <div className="flex flex-wrap gap-2">
        {tabs.map((s, i) => (
          <Button
            variant={tab === i ? "default" : "outline"}
            key={s}
            aria-pressed={tab === i}
            onClick={() => setTab(i)}
          >
            {s}
          </Button>
        ))}
      </div>
      {!d ? (
        <Pending {...request} />
      ) : !d.end ? (
        <div className="panel">
          <Empty>Import transactions to analyse operations.</Empty>
        </div>
      ) : tab === 0 ? (
        <>
          <section className="panel">
            <div className="row flex-wrap gap-3">
              <h2>{alerts.length} unusual demand events</h2>
              <Select
                label="Direction"
                value={filter}
                change={select}
                options={[["", "All signals"], "Spike", "Drop"]}
              />
            </div>
            <p className="note">
              Last 14 days through {fmt(d.end, true)}. Two methods must agree.
              Each item needs 30 prior days. A flag calls for investigation.
            </p>
            {alerts.length ? (
              <div className="mt-6 h-60">
                <ResponsiveContainer>
                  <BarChart data={days}>
                    <CartesianGrid vertical={false} strokeDasharray="4 4" />
                    <XAxis dataKey="day" minTickGap={18} />
                    <YAxis allowDecimals={false} width={35} />
                    <Tooltip />
                    <Legend />
                    <Bar
                      dataKey="Spikes"
                      stackId="a"
                      isAnimationActive={false}
                      fill={palette[0]}
                      maxBarSize={34}
                    />
                    <Bar
                      dataKey="Drops"
                      stackId="a"
                      isAnimationActive={false}
                      fill={palette[3]}
                      maxBarSize={34}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <Empty>No qualifying events in this selection.</Empty>
            )}
          </section>
          {alerts.length > 0 && (
            <section className="panel flush">
              <h2 className="inset">Events by product</h2>
              <Table
                heads={[
                  "Date",
                  "Product",
                  "Store",
                  "Signal",
                  "Units",
                  "Prior mean",
                  "Z-score",
                  "Methods",
                ]}
                rows={alerts.map((r) => [
                  fmt(r.day),
                  product(r.sku),
                  r.store,
                  <span
                    className={r.signal === "Spike" ? "badge" : "badge warn"}
                  >
                    {r.signal}
                  </span>,
                  r.units,
                  r.expected,
                  r.score,
                  r.methods,
                ])}
              />
            </section>
          )}
        </>
      ) : tab === 3 ? (
        <section className="panel flush">
          <div className="inset">
            <h2>Warehouse utilisation</h2>
            <p className="note">
              One stockroom per store. The calculation needs closing stock on{" "}
              {fmt(d.end, true)}, a capacity and a packed volume for every
              reported item. {d.facilities.length} of {cat.stores.length} stores
              have complete measurements.
            </p>
          </div>
          <Table
            heads={[
              "Store",
              "Group",
              "Occupied",
              "Capacity",
              "Utilisation",
              "Risk",
              "Recommendation",
            ]}
            rows={d.facilities.map((r) => [
              r.store,
              r.cluster,
              r.occupied_volume_m3 + " m³",
              r.capacity_m3 + " m³",
              <div>
                {r.utilization_pct}%
                <div className="track">
                  <div
                    style={{ width: Math.min(r.utilization_pct, 100) + "%" }}
                  />
                </div>
              </div>,
              <span
                className={
                  r.capacity_risk === "HIGH"
                    ? "badge bad"
                    : r.capacity_risk === "MEDIUM"
                      ? "badge warn"
                      : "badge"
                }
              >
                {r.capacity_risk}
              </span>,
              r.recommendation,
            ])}
          />
        </section>
      ) : (
        <section className="panel flush">
          <div className="inset">
            <h2>{tabs[tab]}</h2>
            <p className="note">
              Daily sales over the last 28 days. K-means groups similar patterns
              in revenue, volume, variability and days without sales.{" "}
              {groups?.score != null
                ? "Silhouette score " + groups.score + "."
                : "Too few distinct observations to compare groups."}
            </p>
          </div>
          <Table
            heads={[
              tab === 1 ? "Product" : "Store",
              "Group",
              "Profile",
              "Revenue",
              "Units / day",
              "Demand CV",
              "Zero days",
            ]}
            rows={(groups?.rows || []).map((r) => [
              r.product_id ? product(r.product_id) : r.store_id,
              r.cluster,
              r.label,
              money(r.total_revenue),
              number(r.avg_demand),
              r.demand_cv,
              number(r.zero_demand_pct) + "%",
            ])}
          />
        </section>
      )}
      {edit && (
        <Modal title="Set warehouse dimensions" close={() => open(false)}>
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              save(new FormData(e.currentTarget));
            }}
          >
            <Select
              label="Dimension"
              value={kind}
              change={setKind}
              options={[
                ["capacity", "Store capacity"],
                ["volume", "Unit package volume"],
              ]}
            />
            <label>
              {kind === "capacity" ? "Store" : "Product"}
              <select
                key={kind}
                name="code"
                required
                className="w-full border border-line p-2 rounded-lg mt-2"
              >
                {kind === "capacity"
                  ? cat.stores.map((s) => <option key={s}>{s}</option>)
                  : cat.products.map((p) => (
                      <option key={p.sku} value={p.sku}>
                        {p.name}
                      </option>
                    ))}
              </select>
            </label>
            <label>
              Volume in litres
              <input
                type="number"
                min={kind === "capacity" ? 1 : 0.001}
                name="litres"
                required
                step={kind === "capacity" ? 1 : 0.001}
              />
            </label>
            <p className="note">
              Saving replaces the current measurement for this selection.
            </p>
            {error && <p role="alert">{error}</p>}
            <Button disabled={busy}>Save measurement</Button>
          </form>
        </Modal>
      )}
    </>
  );
}
