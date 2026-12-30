import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  TrendingUp,
  Package,
  Users,
  Activity,
  MapPin,
  Menu,
  X,
  Github,
  BookOpen,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import Logo from "./Logo";
import Dashboard from "./Dashboard";
import { Forecast, Inventory, Customers } from "./Science";
import Operations from "./Operations";
import Markets from "./Markets";
import { type Catalog, useData, Pending, Button } from "./lib";

const reports = [
  ["dashboard", "Dashboard", LayoutDashboard, Dashboard],
  ["forecast", "Demand forecast", TrendingUp, Forecast],
  ["inventory", "Inventory", Package, Inventory],
  ["customers", "Customers", Users, Customers],
  ["operations", "Operations", Activity, Operations],
  ["markets", "India prices", MapPin, Markets],
] as const;
const repository = "https://github.com/TheSumitDev4/RetailMind-AI";
function Tour() {
  const [hash, setHash] = useState(location.hash.slice(1));
  const [mobile, show] = useState(false);
  const cat = useData<Catalog>("catalog");
  const [page, title, , Page] =
    reports.find(([key]) => key === hash) ?? reports[0];
  const go = (key: string) => {
    show(false);
    location.hash = key;
  };
  useEffect(() => {
    const change = () => {
      setHash(location.hash.slice(1));
      show(false);
      window.scrollTo(0, 0);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") show(false);
    };
    window.addEventListener("hashchange", change);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("hashchange", change);
      window.removeEventListener("keydown", escape);
    };
  }, []);
  return (
    <div className={"shell" + (mobile ? " show" : "")}>
      {mobile && (
        <button
          className="veil"
          aria-label="Dismiss navigation"
          onClick={() => show(false)}
        />
      )}
      <aside className="sidebar">
        <div className="brand">
          <Logo />
          <Button
            className="mobile"
            size="icon"
            variant="ghost"
            aria-label="Close navigation"
            onClick={() => show(false)}
          >
            <X />
          </Button>
        </div>
        <nav aria-label="Reports">
          <h3>Retail analytics</h3>
          {reports.map(([key, label, Icon]) => (
            <div key={key}>
              {key === "markets" && <h3>Market data</h3>}
              <button
                aria-current={key === page ? "page" : undefined}
                onClick={() => go(key)}
              >
                <Icon />
                {label}
              </button>
            </div>
          ))}
        </nav>
        <div className="footer">
          <a className="help" href={repository + "/blob/main/docs/ML.md"}>
            <BookOpen />
            Model guide
          </a>
          <p className="mx-3 mt-3 text-muted">
            This read-only demo uses saved reports. Run the full app locally for
            imports, training and Gemini.
          </p>
          <a
            className="block mx-3 mt-3 text-primary underline"
            href={repository + "/blob/main/docs/FOUNDATION.md"}
          >
            RetailSync AI · MIT
          </a>
        </div>
      </aside>
      <div className="content">
        <header>
          <Button
            className="mobile"
            variant="ghost"
            size="icon"
            aria-label="Open navigation"
            onClick={() => show(true)}
          >
            <Menu />
          </Button>
          <span className="crumb">India demo</span>
          <span className="sep" />
          <b>{page === "markets" ? "WFP price history" : "Synthetic sales"}</b>
          <span className="grow" />
          <a
            className="flex items-center gap-2 font-semibold text-primary px-2"
            href={repository}
          >
            <Github size={17} />
            GitHub
          </a>
        </header>
        <main className="workspace" aria-label={title}>
          {cat.data ? (
            <Page
              key={page}
              cat={cat.data}
              user={{
                name: "demo",
                role: "viewer",
                currency: "INR",
                ai: false,
              }}
              go={go}
              refresh={cat.reload}
            />
          ) : (
            <Pending {...cat} />
          )}
        </main>
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Tour />);
