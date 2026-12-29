import Markets from "./Markets";
import Operations from "./Operations";
import { useState } from "react";
import {
  Sparkles,
  Download,
  LockKeyhole,
  UploadCloud,
  UserPlus,
} from "lucide-react";
import {
  Select,
  type PageProps,
  api,
  Button,
  Heading,
  Table,
  Modal,
  Pending,
  download,
  useData,
  fmt,
} from "./lib";
import { Bars, Customers, Inventory, Forecast, Models } from "./Science";

function Imports({ user, refresh, cat }: PageProps) {
  const req = useData("imports"),
    d = req.data;
  const [report, view] = useState<any>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const upload = async (form: FormData) => {
    wait(true);
    fail("");
    try {
      const result = await api("imports", form);
      view(result);
      req.reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  };
  return (
    <>
      <Heading title="Data imports">
        <Button
          variant="outline"
          disabled={!d}
          onClick={() =>
            download("sales-template.csv", d.fields.join(",") + "\n")
          }
        >
          <Download />
          CSV template
        </Button>
      </Heading>
      <section className="panel">
        <h2>Import transactions</h2>
        <p className="note">
          CSV or XLSX · up to 5 MiB and 20,000 rows · {user.currency} only. Use
          YYYY-MM-DD dates and unique line IDs. Customer and closing stock
          values are optional. Valid rows are appended and duplicates skipped.
        </p>
        {cat.synthetic && (
          <p className="note">
            This workspace includes synthetic data. Use a separate database for
            real transactions.
          </p>
        )}
        {user.role === "admin" ? (
          <form
            className="flex items-center gap-3 flex-wrap mt-5"
            onSubmit={(e) => {
              e.preventDefault();
              upload(new FormData(e.currentTarget));
            }}
          >
            <div>
              <input
                className="py-2 file:font-semibold file:text-primary file:mr-3"
                aria-label="Sales file"
                name="file"
                type="file"
                accept=".csv,.xlsx"
                required
              />
            </div>
            <Button disabled={busy}>
              <UploadCloud />
              {busy ? "Processing…" : "Import file"}
            </Button>
          </form>
        ) : (
          <p className="flex items-center gap-2 mt-5 text-muted">
            <LockKeyhole size={16} />
            Only administrators can upload files.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
      </section>
      {!d ? (
        <Pending {...req} />
      ) : (
        <div className="panel flush">
          <h2 className="inset">Import history</h2>
          <Table
            heads={[
              "Source",
              "Processed",
              "Accepted",
              "Duplicates",
              "Rejected",
              "Report",
            ]}
            rows={d.batches.map((b: any) => [
              b.filename,
              fmt(b.at, true),
              b.report.accepted,
              b.report.duplicates,
              b.report.rejected,
              <Button size="bare" variant="link" onClick={() => view(b.report)}>
                {b.report.failed ? "Failed · " : ""}Details
              </Button>,
            ])}
          />
        </div>
      )}
      {report && (
        <Modal
          title="Processing report"
          close={() => {
            view(undefined);
            refresh();
          }}
        >
          <div className="grid gap-3">
            {Object.entries(report)
              .filter(([k]) => k !== "issues")
              .map(([k, v]) => (
                <div key={k} className="row capitalize">
                  {k}
                  <b>{String(v)}</b>
                </div>
              ))}
            {report.issues.map((x: string, i: number) => (
              <p key={i} role="alert">
                {x}
              </p>
            ))}
          </div>
        </Modal>
      )}
    </>
  );
}
function Admin() {
  const req = useData("admin"),
    d = req.data;
  const [error, fail] = useState(""),
    [open, show] = useState(false),
    [busy, set] = useState(false);
  const action = async (path: string, form?: FormData) => {
    fail("");
    set(true);
    try {
      await api(
        "admin/users" + path,
        form ? Object.fromEntries(form) : {},
        form ? "POST" : "PATCH",
      );
      show(false);
      req.reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      set(false);
    }
  };
  return (
    <>
      <Heading title="Administration">
        <Button
          onClick={() => {
            fail("");
            show(true);
          }}
        >
          <UserPlus />
          New analyst
        </Button>
      </Heading>
      {!open && error && <p role="alert">{error}</p>}
      {!d ? (
        <Pending {...req} />
      ) : (
        <>
          <div className="panel flush">
            <h2 className="inset">Access control</h2>
            <Table
              heads={["Username", "Role", "Status", "Access"]}
              rows={d.users.map((x: any) => [
                x.name,
                x.role,
                x.active ? "Active" : "Suspended",
                x.role === "admin" || x.name === "demo" ? (
                  "Managed by server"
                ) : (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy}
                    onClick={() => action("/" + encodeURIComponent(x.name))}
                  >
                    {x.active ? "Suspend" : "Enable"}
                  </Button>
                ),
              ])}
            />
          </div>
          <div className="panel flush">
            <h2 className="inset">Audit log</h2>
            <Table
              heads={["Time (IST)", "Account", "Action"]}
              rows={d.events.map((x: any) => [
                new Date(
                  x.at.endsWith("Z") || x.at.includes("+") ? x.at : x.at + "Z",
                ).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }),
                x.actor,
                x.action,
              ])}
            />
          </div>
        </>
      )}
      {open && (
        <Modal title="New analyst" close={() => show(false)}>
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              action("", new FormData(e.currentTarget));
            }}
          >
            <label>
              Username
              <input required name="name" minLength={2} maxLength={40} />
            </label>
            <label>
              Password · at least 12 characters
              <input
                type="password"
                required
                name="password"
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <Button disabled={busy}>Create analyst</Button>
          </form>
        </Modal>
      )}
    </>
  );
}
function Analyst({ user, cat }: PageProps) {
  const [tool, pick] = useState("sales"),
    [metric, setMetric] = useState("revenue"),
    [group, groupBy] = useState("store"),
    [period, setPeriod] = useState("30"),
    [store, scope] = useState("");
  const [question, set] = useState(""),
    [busy, wait] = useState(false),
    [answer, result] = useState<any>(),
    [error, fail] = useState("");
  const run = async (local = false) => {
    fail("");
    wait(true);
    result(null);
    try {
      result(
        local
          ? await api("reports", {
              tool,
              ...(tool === "sales"
                ? { metric, group, days: Number(period) }
                : {}),
              ...(store && tool !== "customers" ? { store } : {}),
            })
          : await api("ask", { question }),
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  };
  return (
    <>
      <Heading title="AI analyst" />
      <section className="panel">
        <div className="flex gap-3 items-center">
          <span className="tile">
            <Sparkles size={18} />
          </span>
          <h2>Ask about your business</h2>
        </div>
        {!user.ai ? (
          <>
            <p className="note">
              Gemini is disabled.{" "}
              {user.name === "demo"
                ? "AI reports require a named account and a server-side Gemini API key."
                : "Set GEMINI_API_KEY on the server and restart to enable reports."}{" "}
              Calculated reports remain available.
            </p>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              run();
            }}
          >
            <p className="note">
              Your question, catalog labels and aggregate results are sent to
              Gemini. Omit confidential information.
            </p>
            <textarea
              placeholder="Which stores generated the most profit in the last 30 days?"
              aria-label="Business question"
              required
              rows={3}
              minLength={4}
              maxLength={600}
              value={question}
              onChange={(e) => set(e.target.value)}
            />
            <Button disabled={busy}>
              {busy ? "Analysing…" : "Generate report"}
            </Button>
          </form>
        )}
        {error && (
          <p role="alert" className="mt-4">
            {error}
          </p>
        )}
      </section>
      <section className="panel">
        <h2>Local report builder</h2>
        <p className="note">
          Calculate results directly from your workspace without sending data to
          Gemini.
        </p>
        <form
          className="flex flex-wrap gap-3 mt-5"
          onSubmit={(e) => {
            e.preventDefault();
            run(true);
          }}
        >
          <Select
            label="Report type"
            value={tool}
            change={pick}
            options={[
              ["sales", "Sales"],
              ["forecast", "Demand forecast"],
              ["inventory", "Reorder quantities"],
              ["customers", "Customer segments"],
            ]}
          />
          {tool === "sales" && (
            <>
              <Select
                label="Report metric"
                value={metric}
                change={setMetric}
                options={[
                  ["revenue", "Revenue"],
                  ["profit", "Profit"],
                  ["orders", "Orders"],
                  ["units", "Units"],
                ]}
              />
              <Select
                label="Group report by"
                value={group}
                change={groupBy}
                options={[
                  ["store", "By store"],
                  ["category", "By category"],
                  ["product", "By product"],
                  ["day", "By day"],
                ]}
              />
              <Select
                label="Report period"
                value={period}
                change={setPeriod}
                options={[
                  ["7", "Last 7 days"],
                  ["30", "Last 30 days"],
                  ["90", "Last 90 days"],
                ]}
              />
            </>
          )}
          {tool !== "customers" && (
            <Select
              label="Report store"
              value={store}
              change={scope}
              options={[["", "All stores"], ...cat.stores]}
            />
          )}
          <Button disabled={busy}>
            {busy ? "Calculating…" : "Run local report"}
          </Button>
        </form>
      </section>
      {answer && (
        <>
          <section className="panel">
            <div className="row flex-wrap gap-3">
              <h2>Calculated results</h2>
              <Button
                variant="outline"
                onClick={() =>
                  download(
                    "analyst-report.json",
                    JSON.stringify(answer, null, 2),
                  )
                }
              >
                <Download />
                Export report
              </Button>
            </div>
            <p className="note">
              {answer.evidence.title} · {answer.plan.store || "All stores"} ·{" "}
              {answer.plan.sku || "All products"}
            </p>
            <Bars rows={answer.evidence.rows} />
          </section>
          {answer.advice && (
            <section className="panel">
              <h2>AI-generated recommendation</h2>
              <p className="mt-3">{answer.advice}</p>
              <small className="mt-3">
                Check the calculated results before making decisions.
              </small>
            </section>
          )}
        </>
      )}
    </>
  );
}
export const pages: Record<string, React.ComponentType<PageProps>> = {
  forecast: Forecast,
  markets: Markets,
  operations: Operations,
  inventory: Inventory,
  customers: Customers,
  models: Models,
  admin: Admin,
  imports: Imports,
  analyst: Analyst,
};
