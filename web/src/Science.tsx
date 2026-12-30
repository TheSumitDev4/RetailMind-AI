import { tour } from "./snapshot";
import { useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  Tooltip,
  CartesianGrid,
  XAxis,
  YAxis,
  Legend,
  BarChart,
  Bar,
  Cell,
} from "recharts";
import { Download, RefreshCw, Store } from "lucide-react";
import {
  api,
  Button,
  Select,
  Heading,
  Table,
  Pending,
  Empty,
  useData,
  fmt,
  csv,
  download,
  palette,
  qs,
  number,
  money,
  type PageProps,
  type Catalog,
  Modal,
} from "./lib";

export function Bars({ rows }: { rows: { name: string; value: number }[] }) {
  return (
    <div style={{ height: Math.max(195, rows.length * 35) }}>
      <ResponsiveContainer>
        <BarChart layout="vertical" margin={{ right: 20 }} data={rows}>
          <XAxis type="number" />
          <YAxis width={110} type="category" dataKey="name" interval={0} />
          <Tooltip />
          <Bar
            dataKey="value"
            name="Value"
            radius={[0, 5, 5, 0]}
            maxBarSize={20}
            isAnimationActive={false}
          >
            {rows.map((_, i) => (
              <Cell key={i} fill={palette[i % palette.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
function Scope({
  cat,
  store,
  sku,
  change,
  product,
}: {
  cat: Catalog;
  store: string;
  sku: string;
  change: (v: string) => void;
  product: (v: string) => void;
}) {
  return (
    <>
      <Select
        icon={<Store size={16} />}
        label="Store"
        value={store}
        change={change}
        options={[["", "All stores"], ...cat.stores]}
      />
      <Select
        label="Product"
        value={sku}
        change={product}
        options={[
          ["", "All products"],
          ...cat.products.map((p) => [p.sku, p.name]),
        ]}
      />
    </>
  );
}
function Scores({ data }: { data: any }) {
  return (
    <div className="panel flush">
      <div className="inset">
        <h2>Validation results</h2>
        <p className="note">Two 14-day windows · lowest MAE wins</p>
      </div>
      <Table
        heads={["Model", "MAE", "RMSE", "WAPE", "sMAPE"]}
        rows={Object.keys(data.metrics).map((k) => {
          const m = data.metrics[k];
          return [
            <span className={k === data.winner ? "text-primary font-bold" : ""}>
              {k}
              {k === data.winner ? " ✓" : ""}
            </span>,
            m.mae,
            m.rmse,
            m.wape == null ? "—" : m.wape + "%",
            data.smape?.[k] != null ? data.smape[k] + "%" : "—",
          ];
        })}
      />
    </div>
  );
}
export function Forecast({ cat }: PageProps) {
  const [store, set] = useState(""),
    [sku, choose] = useState(""),
    [focus, show] = useState("");
  const req = useData("forecast" + qs({ store, sku })),
    d = req.data;
  const models = d ? Object.keys(d.metrics) : [];
  const model = focus || d?.winner;
  const last = d?.history.at(-1);
  return (
    <>
      <Heading title="Demand forecast">
        <Scope
          cat={cat}
          store={store}
          sku={sku}
          change={set}
          product={choose}
        />
        <Button
          disabled={!d}
          onClick={() => download("forecast.csv", csv(d.future))}
        >
          <Download />
          Export
        </Button>
      </Heading>
      {!d ? (
        <Pending {...req} />
      ) : (
        <>
          <section className="panel">
            <div className="row flex-wrap gap-3">
              <div>
                <h2>
                  {number(
                    Math.round(
                      d.future.reduce((s: number, x: any) => s + x[model], 0),
                    ),
                  )}{" "}
                  units over the next 14 days
                </h2>
                <p className="note">
                  {fmt(d.future[0].day)} – {fmt(d.future.at(-1).day, true)} ·{" "}
                  {d.version
                    ? "Saved version " + d.version
                    : tour
                      ? "Saved estimate"
                      : "On-demand estimate"}{" "}
                  · Best validation score from {d.winner}
                </p>
              </div>
              <Select
                label="Model"
                value={model}
                change={show}
                options={models}
              />
            </div>
            <div className="h-80 mt-6">
              <ResponsiveContainer>
                <LineChart
                  data={[
                    ...d.history.slice(0, -1),
                    { ...last, [model]: last.actual },
                    ...d.future,
                  ]}
                  margin={{ right: 24 }}
                >
                  <CartesianGrid vertical={false} strokeDasharray="3 4" />
                  <XAxis
                    dataKey="day"
                    tickFormatter={(v) => fmt(v)}
                    minTickGap={25}
                  />
                  <YAxis width={42} />
                  <Tooltip labelFormatter={(v) => fmt(String(v), true)} />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="actual"
                    name="Actual units"
                    stroke={palette[0]}
                    strokeWidth={2.7}
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey={model}
                    stroke={palette[2]}
                    strokeWidth={2.7}
                    strokeDasharray="5 4"
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
          <div className="duo">
            <Scores data={d} />
            <section className="panel">
              <h2>XGBoost feature impact</h2>
              <p className="note">
                Mean absolute SHAP contribution in units over the forecast
                horizon
              </p>
              <Bars
                rows={Object.keys(d.shap)
                  .map((name) => ({ name, value: d.shap[name] }))
                  .sort((a, b) => b.value - a.value)}
              />
            </section>
          </div>
        </>
      )}
    </>
  );
}
export function Models({ cat, user }: PageProps) {
  const [store, set] = useState(""),
    [sku, choose] = useState(""),
    [confirm, open] = useState(false),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [selected, pick] = useState<number>();
  const req = useData("runs"),
    d = req.data,
    drift = d?.drift;
  const run = d?.runs.find((r: any) => r.id === selected) || d?.runs[0];
  const train = async () => {
    wait(true);
    fail("");
    try {
      await api("runs", { store: store || null, sku: sku || null });
      pick(undefined);
      req.reload();
      open(false);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  };
  return (
    <>
      <Heading title="Model monitoring">
        {user.role === "admin" && (
          <Button onClick={() => open(true)}>
            <RefreshCw />
            Retrain model
          </Button>
        )}
      </Heading>
      {!d ? (
        <Pending {...req} />
      ) : (
        <>
          {drift && (
            <div className="panel">
              <div className="row">
                <h2>Demand drift</h2>
                <span className={drift.flag ? "badge warn" : "badge"}>
                  {drift.flag ? "Review shift" : "Stable"}
                </span>
              </div>
              <p className="note">
                Mean daily units across all stores changed from{" "}
                {number(drift.reference)} in the reference 84 days to{" "}
                {number(drift.recent)} in the latest 28 days. Standardised shift
                of {drift.shift} against a 0.5 threshold.
              </p>
            </div>
          )}
          <div className="panel flush">
            <div className="inset">
              <h2>Training history</h2>
              <p className="note">
                Select a version to inspect its validation metrics and MLflow
                run.
              </p>
            </div>
            <Table
              heads={[
                "Version",
                "Trained",
                "Scope",
                "Data through",
                "Best method",
                "MAE",
              ]}
              rows={d.runs.map((r: any) => [
                <Button variant="link" size="bare" onClick={() => pick(r.id)}>
                  v{r.id}
                  {run?.id === r.id ? " ✓" : ""}
                </Button>,
                fmt(r.at, true),
                [r.store || "All stores", r.sku || "All products"].join(" · "),
                fmt(r.cutoff, true),
                r.result.winner,
                r.result.metrics[r.result.winner].mae,
              ])}
            />
          </div>
          {run && (
            <div className="duo">
              <Scores data={run.result} />
              <div className="panel">
                <h2>Version {run.id}</h2>
                <p className="note">MLflow run</p>
                <code className="break-all">{run.mlflow_id}</code>
                <p className="note">
                  Data batch {run.batch_id} · {run.result.drift.shift}{" "}
                  standardised shift at training
                </p>
                <Button
                  className="mt-5"
                  onClick={() =>
                    download(
                      "version-" + run.id + ".json",
                      JSON.stringify(run, null, 2),
                    )
                  }
                  variant="outline"
                >
                  <Download />
                  Download evaluation
                </Button>
              </div>
            </div>
          )}
        </>
      )}
      {confirm && (
        <Modal title="Retrain demand model" close={() => !busy && open(false)}>
          <div className="grid gap-4">
            <Scope
              cat={cat}
              store={store}
              change={set}
              sku={sku}
              product={choose}
            />
            <p>
              This will validate all forecasting methods, save the XGBoost and
              random forest artifacts and use the new version for this scope.
            </p>
            {error && <p role="alert">{error}</p>}
            <Button disabled={busy} onClick={train}>
              {busy ? "Training…" : "Confirm training"}
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}

type Stock = {
  name: string;
  sku: string;
  store: string;
  units: number;
  point: number;
  safety: number;
  reorder: number;
  coverage: number | null;
  excess: number;
  turnover: number | null;
  risk: string;
  as_of: string;
};
export function Inventory({ cat }: PageProps) {
  const [lead, L] = useState(7),
    [review, R] = useState(14),
    [service, S] = useState("95"),
    [store, filter] = useState(""),
    [status, select] = useState(""),
    [search, find] = useState("");
  const req = useData<Stock[]>(
      "inventory" + qs({ lead, review, service, store }),
    ),
    d = req.data;
  const rows =
    d?.filter(
      (x) =>
        (!status || x.risk === status) &&
        (x.name + " " + x.sku).toLowerCase().includes(search.toLowerCase()),
    ) || [];
  return (
    <>
      <Heading title="Inventory">
        <Select
          label="Store"
          value={store}
          change={filter}
          options={[["", "All stores"], ...cat.stores]}
        />
        <Button
          disabled={!rows.length}
          onClick={() => download("inventory.csv", csv(rows))}
        >
          <Download />
          Export
        </Button>
      </Heading>
      <section className="panel">
        <div className="row flex-wrap gap-2">
          <h2>Reorder simulator</h2>
          <Button
            variant="link"
            size="bare"
            onClick={() => {
              L(7);
              R(14);
              S("95");
            }}
          >
            Reset assumptions
          </Button>
        </div>
        <p className="note">
          Explore stock requirements without placing orders. Based on the last
          30 days of demand and the latest reported closing stock.
        </p>
        <div className="grid gap-6 md:grid-cols-3 mt-6">
          {tour ? (
            <div className="row">
              <span>Lead time</span>
              <Select
                label="Lead time"
                value={String(lead)}
                change={(v) => L(+v)}
                options={[3, 7, 14, 30].map((n) => [String(n), n + " days"])}
              />
            </div>
          ) : (
            <label>
              Lead time · <b>{lead} days</b>
              <input
                type="range"
                min={1}
                max={60}
                value={lead}
                onChange={(e) => L(+e.target.value)}
              />
            </label>
          )}
          {tour ? (
            <div className="row">
              <span>Review period</span>
              <Select
                label="Review period"
                value={String(review)}
                change={(v) => R(+v)}
                options={[7, 14, 30].map((n) => [String(n), n + " days"])}
              />
            </div>
          ) : (
            <label>
              Review period · <b>{review} days</b>
              <input
                type="range"
                min={1}
                max={90}
                value={review}
                onChange={(e) => R(+e.target.value)}
              />
            </label>
          )}
          <div className="row">
            <span>Service level</span>
            <Select
              label="Service level"
              value={service}
              change={S}
              options={["90", "95", "99"].map((v) => [v, v + "%"])}
            />
          </div>
        </div>
      </section>
      <div className="panel flush">
        <div className="row inset flex-wrap gap-3">
          <h2>Stock by location</h2>
          <div className="row flex-wrap gap-2">
            <div>
              <input
                aria-label="Find products"
                value={search}
                onChange={(e) => find(e.target.value)}
                placeholder="Product or SKU"
              />
            </div>
            <Select
              label="Status"
              value={status}
              change={select}
              options={[
                ["", "All statuses"],
                "Out of stock",
                "Stockout risk",
                "Overstock",
                "No recent sales",
                "Healthy",
              ]}
            />
          </div>
        </div>
        {!d ? (
          <Pending {...req} />
        ) : !d.length ? (
          <Empty>No stock snapshots in the latest 30 days.</Empty>
        ) : (
          <>
            <div className="px-6 pb-4 text-muted">
              {rows.length} items ·{" "}
              {number(rows.reduce((sum, x) => sum + x.reorder, 0))} units
              recommended · {money(rows.reduce((sum, x) => sum + x.excess, 0))}{" "}
              above target at cost
            </div>
            <Table
              heads={[
                "Product",
                "Store",
                "As of",
                "On hand",
                "Safety stock",
                "Reorder point",
                "Turnover",
                "Cover (days)",
                "Excess value",
                "Status",
                "Order qty",
              ]}
              rows={rows.map((r) => [
                r.name,
                r.store,
                fmt(r.as_of),
                r.units,
                r.safety,
                r.point,
                r.turnover == null ? "—" : r.turnover + "×",
                r.coverage ?? "—",
                money(r.excess),
                <span
                  className={
                    r.risk === "Healthy"
                      ? "badge"
                      : r.risk === "Overstock"
                        ? "badge warn"
                        : "badge bad"
                  }
                >
                  {r.risk}
                </span>,
                r.reorder,
              ])}
            />
          </>
        )}
      </div>
    </>
  );
}
export function Customers() {
  const req = useData("customers"),
    d = req.data;
  return (
    <>
      <Heading title="Customer intelligence" />
      {!d ? (
        <Pending {...req} />
      ) : !d.count ? (
        <div className="panel">
          <Empty>
            Import transactions with customer identifiers to enable
            segmentation.
          </Empty>
        </div>
      ) : (
        <>
          <div className="panel flush">
            <div className="inset">
              <h2>{number(d.count)} customers · RFM segments</h2>
              <p className="note">
                K-means clusters based on days since last purchase, order
                frequency and total spend. Values are averages per customer.
              </p>
            </div>
            <Table
              heads={[
                "Cluster",
                "Customers",
                "Recency",
                "Orders",
                "Spend",
                "12-month sales estimate",
                "Churn risk",
              ]}
              rows={d.segments.map((s: any) => [
                s.id + " · " + s.name,
                number(s.count),
                s.recency + " days",
                s.frequency,
                money(s.monetary),
                money(s.value),
                s.churn == null ? "—" : s.churn + "%",
              ])}
            />
          </div>
          <section className="panel">
            <h2>Historical validation</h2>
            <p className="note">
              {d.validation?.churn ? (
                <>
                  For {number(d.validation.churn.customers)} customers known on{" "}
                  {fmt(d.validation.churn.origin, true)},{" "}
                  {d.validation.churn.observed_pct}% placed no order over the
                  next 60 days. Brier score {d.validation.churn.brier} (lower is
                  better).{" "}
                  {d.validation.churn.auc != null && (
                    <>ROC AUC {d.validation.churn.auc}.</>
                  )}
                </>
              ) : (
                "Churn validation requires 240 days of identified sales history and enough returning and inactive customers."
              )}
            </p>
            <p className="note">
              {d.validation?.value ? (
                <>
                  For {number(d.validation.value.customers)} customers known on{" "}
                  {fmt(d.validation.value.origin, true)}, the{" "}
                  {d.validation.value.adjusted
                    ? "retention-adjusted"
                    : "unadjusted"}{" "}
                  annual estimate missed actual sales by{" "}
                  {money(d.validation.value.mae)} per customer on average
                  (absolute error).
                </>
              ) : (
                "Annual value validation requires 180 days of history for at least 30 customers in the cohort and a further 365 days of sales."
              )}
            </p>
          </section>
          <div className="duo">
            <section className="panel">
              <h2>Customer distribution</h2>
              <Bars
                rows={d.segments.map((s: any) => ({
                  name: s.id + " · " + s.name,
                  value: s.count,
                }))}
              />
              <p className="note">
                CLV estimates annualised spend{" "}
                {d.churn
                  ? "adjusted for the likelihood of no order in 60 days."
                  : "without retention adjustment. More history or churn examples are needed."}
              </p>
            </section>
            <section className="panel">
              <h2>Segment recommendations</h2>
              {d.segments.map((s: any, i: number) => (
                <div
                  key={s.id}
                  className="mt-5 pl-4 border-l-3"
                  style={{ borderColor: palette[i] }}
                >
                  <b>
                    {s.id} · {s.name}
                  </b>
                  <p className="note">{s.tip}</p>
                </div>
              ))}
            </section>
          </div>
        </>
      )}
    </>
  );
}
