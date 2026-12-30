import { tour, snapshot } from "./snapshot";
import { useEffect, useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { ChevronDown, X, AlertCircle, Database } from "lucide-react";
import { Button } from "./components/ui/button";
export { Button };
export type User = {
  name: string;
  role: string;
  ai: boolean;
  currency: string;
};
export type Catalog = {
  first: string;
  last: string;
  products: { name: string; sku: string; category: string }[];
  stores: string[];
  synthetic: boolean;
};
export type PageProps = {
  user: User;
  cat: Catalog;
  go: (s: string) => void;
  refresh: () => void;
};
export let currency = "INR";
export function setCurrency(value: string) {
  currency = value;
}
export const number = (v: number) =>
  v.toLocaleString(currency === "INR" ? "en-IN" : "en-GB", {
    maximumFractionDigits: 1,
  });
export const money = (v: number, compact = false) =>
  v == null
    ? "—"
    : compact && currency === "INR"
      ? "₹" +
        (Math.abs(v) >= 10000000
          ? number(v / 10000000) + " Cr"
          : Math.abs(v) >= 100000
            ? number(v / 100000) + " L"
            : Math.abs(v) >= 1000
              ? number(v / 1000) + "K"
              : number(v))
      : v.toLocaleString(currency === "INR" ? "en-IN" : "en-GB", {
          style: "currency",
          currency,
          notation: compact ? "compact" : "standard",
          maximumFractionDigits: compact ? 1 : 0,
          minimumFractionDigits: 0,
        });
export const fmt = (s: string, year = false) =>
  s
    ? new Date(s.slice(0, 10) + "T00:00:00Z").toLocaleDateString(
        currency === "INR" ? "en-IN" : "en-GB",
        {
          month: "short",
          day: "numeric",
          year: year ? "numeric" : undefined,
          timeZone: "UTC",
        },
      )
    : "—";
export const shift = (s: string, n: number) =>
  new Date(Date.parse(s) + 86400000 * n).toISOString().slice(0, 10);
export const qs = (params: Record<string, string | number>) =>
  "?" +
  new URLSearchParams(
    Object.entries(params)
      .filter(([, v]) => v !== "")
      .map(([k, v]) => [k, String(v)]),
  );
export async function api<T = any>(
  path: string,
  body?: unknown,
  method?: string,
): Promise<T> {
  if (tour) {
    if (body || method) throw Error("The public tour is read-only.");
    return snapshot<T>(path);
  }
  const form = body instanceof FormData;
  const res = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "X-RetailMind": "1",
      ...(!form && body ? { "Content-Type": "application/json" } : {}),
    },
    body: form ? body : JSON.stringify(body),
  });
  const data = await res
    .json()
    .catch(() => ({ detail: "Service unavailable. Please retry." }));
  if (!res.ok) {
    if (res.status === 401 && path !== "login")
      window.dispatchEvent(new Event("expired"));
    throw Error(data.detail || "Request failed.");
  }
  return data;
}
export function useData<T = any>(path: string) {
  const [result, set] = useState<{ data?: T; error?: string }>({});
  const [version, bump] = useState(0);
  useEffect(() => {
    let active = true;
    set({});
    if (path)
      api<T>(path)
        .then((data) => {
          if (active) set({ data });
        })
        .catch((e) => {
          if (active) set({ error: e.message });
        });
    return () => {
      active = false;
    };
  }, [path, version]);
  return { ...result, reload: () => bump((v) => v + 1) };
}
export function csv(rows: Record<string, unknown>[]) {
  if (!rows.length) return "";
  const quote = (v: unknown) => {
    let str = String(v ?? "");
    if (typeof v === "string" && /^[\s]*[=+@-]/.test(str)) str = "'" + str;
    return '"' + str.replaceAll('"', '""') + '"';
  };
  const cols = Object.keys(rows[0]);
  return [
    cols.map(quote).join(","),
    ...rows.map((row) => cols.map((k) => quote(row[k])).join(",")),
  ].join("\r\n");
}
export function download(name: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([content], {
      type: name.endsWith("csv") ? "text/csv" : "text/plain",
    }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  return (
    <Dialog.Root open onOpenChange={(open) => !open && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-[#18213d]/30 z-40" />
        <Dialog.Content aria-describedby={undefined} className="modal">
          <div className="row mb-5">
            <Dialog.Title className="text-lg font-semibold">
              {title}
            </Dialog.Title>
            <Dialog.Close asChild>
              <Button aria-label="Close" size="icon" variant="ghost">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Select({
  label,
  value,
  change,
  options,
  icon,
}: {
  label: string;
  value: string;
  change: (v: string) => void;
  options: (string | string[])[];
  icon?: ReactNode;
}) {
  return (
    <label className="select">
      {icon}
      <select
        aria-label={label}
        value={value}
        onChange={(e) => change(e.target.value)}
      >
        {options.map((opt) => {
          const [key, name] = typeof opt === "string" ? [opt, opt] : opt;
          return (
            <option key={key} value={key}>
              {name}
            </option>
          );
        })}
      </select>
      <ChevronDown size={14} />
    </label>
  );
}
export function Pending({
  error,
  reload,
}: {
  error?: string;
  reload?: () => void;
}) {
  return error ? (
    <div role="alert" className="panel flex items-center gap-3 text-red-700">
      <AlertCircle size={18} />
      {error}
      {reload && (
        <Button variant="outline" onClick={reload}>
          Retry
        </Button>
      )}
    </div>
  ) : (
    <div
      aria-label="Loading"
      role="status"
      className="space-y-5 animate-pulse motion-reduce:animate-none"
    >
      <div className="bg-slate-200 rounded-xl h-32" />
      <div className="bg-slate-200 rounded-xl h-80" />
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="text-muted text-center py-12 px-4">
      <Database className="mx-auto mb-3" size={22} />
      {children}
    </div>
  );
}
export function Heading({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="row flex-wrap gap-4">
      <h1>{title}</h1>
      <div className="flex items-center flex-wrap gap-2.5">{children}</div>
    </div>
  );
}
export function Table({
  heads,
  rows,
}: {
  heads: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table>
        <thead>
          <tr>
            {heads.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <Empty>No matching records.</Empty>}
    </div>
  );
}
export const palette = [
  "#7054eb",
  "#4295f6",
  "#20bba3",
  "#ffae51",
  "#ec78a1",
  "#9d8cf6",
  "#65869e",
];
