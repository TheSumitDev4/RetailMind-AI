import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import {
  MapPin,
  LayoutDashboard,
  Activity,
  TrendingUp,
  Package,
  Users,
  Database,
  ShieldCheck,
  Sparkles,
  PanelLeft,
  ChevronRight,
  Search,
  Bell,
  LogOut,
  X,
  ChartNoAxesCombined,
  BookOpen,
  Boxes,
  Menu,
  ChevronDown,
  PanelLeftClose,
  TriangleAlert,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import {
  api,
  type User,
  type Catalog,
  Pending,
  Button,
  Modal,
  useData,
  setCurrency,
  Empty,
  fmt,
} from "./lib";
import Dashboard from "./Dashboard";
import { pages } from "./Pages";
const links = [
  ["dashboard", "Dashboard", LayoutDashboard, "Analytics"],
  ["forecast", "Demand forecast", TrendingUp],
  ["inventory", "Inventory", Package],
  ["customers", "Customers", Users],
  ["operations", "Operations", Activity],
  ["markets", "India prices", MapPin, "Intelligence"],
  ["analyst", "AI analyst", Sparkles],
  ["models", "Model monitoring", ChartNoAxesCombined],
  ["imports", "Data imports", Database, "Workspace"],
  ["admin", "Administration", ShieldCheck],
] as const;
function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 36 36" width="34" height="34" fill="none">
        <rect width="36" height="36" rx="10" fill="#6946ee" />
        <path
          d="M9 25v-8m8 8V12m8 13V7"
          stroke="white"
          strokeWidth="4"
          strokeLinecap="round"
        />
        <path d="m23 8 2-3 2 3" fill="#fff" />
      </svg>
      RetailMind <span>AI</span>
    </span>
  );
}

function App() {
  const [user, setUser] = useState<User | null>(),
    [demo, allow] = useState(false),
    [error, fail] = useState(""),
    [busy, setBusy] = useState(false);
  const auth = (u: User | null) => {
    if (u) setCurrency(u.currency);
    setUser(u);
    fail("");
  };
  useEffect(() => {
    api("session")
      .then(async (s) => {
        allow(s.demo);
        auth(
          !s.user && s.demo && location.hash !== "#signin"
            ? await api("demo", {})
            : s.user,
        );
      })
      .catch((e) => fail(e.message));
    const expired = () => auth(null);
    window.addEventListener("expired", expired);
    return () => window.removeEventListener("expired", expired);
  }, []);
  function login(data?: FormData) {
    setBusy(true);
    api(data ? "login" : "demo", data ? Object.fromEntries(data) : {})
      .then((u) => {
        if (location.hash === "#signin") location.hash = "dashboard";
        auth(u);
      })
      .catch((e) => fail(e.message))
      .finally(() => setBusy(false));
  }
  if (user === undefined)
    return (
      <main className="p-10">
        <Pending error={error} reload={() => location.reload()} />
      </main>
    );
  if (!user)
    return (
      <main className="min-h-screen grid place-items-center p-5">
        <form
          className="panel grid gap-5 w-full max-w-sm"
          onSubmit={(e) => {
            e.preventDefault();
            login(new FormData(e.currentTarget));
          }}
        >
          <Logo />
          <h1>Sign in</h1>
          <label>
            Username
            <input name="name" required autoComplete="username" />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              required
              minLength={12}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <Button disabled={busy}>Sign in</Button>
          {demo && (
            <Button
              type="button"
              disabled={busy}
              onClick={() => login()}
              variant="outline"
            >
              Open demo workspace
            </Button>
          )}
        </form>
      </main>
    );
  return (
    <Shell
      user={user}
      logout={async () => {
        await api("logout", {});
        location.hash = "signin";
        auth(null);
      }}
    />
  );
}
function Shell({ user, logout }: { user: User; logout: () => void }) {
  const cat = useData<Catalog>("catalog");
  const [hash, setHash] = useState(location.hash.slice(1)),
    [modal, open] = useState(""),
    [search, query] = useState(""),
    [collapse, toggle] = useState(false),
    [mobile, show] = useState(false);
  const nav = links.filter(([key]) => key !== "admin" || user.role === "admin");
  const [page, title] = nav.find(([k]) => k === hash) || nav[0];
  const name = user.name === "demo" ? "Demo User" : user.name,
    initials = user.name === "demo" ? "DU" : name.slice(0, 2).toUpperCase();
  const go = (p: string) => {
    location.hash = p;
    show(false);
    open("");
  };
  useEffect(() => {
    const move = () => {
      setHash(location.hash.slice(1));
      window.scrollTo(0, 0);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        query("");
        open("Search workspace");
      }
      if (e.key === "Escape") show(false);
    };
    window.addEventListener("keydown", key);
    window.addEventListener("hashchange", move);
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener("hashchange", move);
    };
  }, []);
  const alerts = useData<any[]>("inventory");
  const risk = alerts.data?.filter((r) => r.reorder > 0) || [];
  const Page = page === "dashboard" ? Dashboard : pages[page];
  const results = nav.filter(([, n]) =>
    n.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <div
      className={
        "shell " + (collapse ? "collapsed " : "") + (mobile ? "show" : "")
      }
    >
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
        <nav>
          {nav.map(([key, n, Icon, section]) => (
            <div key={key}>
              {section && <h3>{section}</h3>}
              <button
                aria-current={key === page ? "page" : undefined}
                onClick={() => go(key)}
              >
                <Icon />
                {n}
                {key === "analyst" && <small aria-hidden="true">AI</small>}
              </button>
            </div>
          ))}
        </nav>
        <div className="footer">
          <button className="help" onClick={() => open("Workspace guide")}>
            <BookOpen />
            Workspace guide
          </button>
          <button className="source" onClick={() => go("imports")}>
            <span className="tile">
              <Boxes size={18} />
            </span>
            <span>
              {cat.data?.synthetic ? "India demo" : "Retail workspace"}
              <small>
                {cat.data?.synthetic ? "Synthetic data" : "Imported data"}
              </small>
            </span>
            <ChevronRight size={15} />
          </button>
        </div>
      </aside>
      <div className="content">
        <header>
          <Button
            aria-label="Toggle sidebar"
            variant="ghost"
            size="icon"
            className="desktop -ml-2"
            onClick={() => toggle(!collapse)}
          >
            {collapse ? <PanelLeft /> : <PanelLeftClose />}
          </Button>
          <Button
            aria-label="Open navigation"
            variant="ghost"
            size="icon"
            className="mobile"
            onClick={() => show(true)}
          >
            <Menu />
          </Button>
          <span className="sep" />
          <span className="crumb">
            Workspace <ChevronRight size={14} />
          </span>
          <b>{title}</b>
          <div className="grow" />
          <button
            aria-label="Search workspace"
            className="search"
            onClick={() => {
              query("");
              open("Search workspace");
            }}
          >
            <Search size={16} />
            <span>Search...</span>
            <kbd>⌘ K</kbd>
          </button>
          <button
            className="bell"
            aria-label="Inventory alerts"
            onClick={() => open("Inventory alerts")}
          >
            <Bell size={19} />
            {risk.length > 0 && <i />}
          </button>
          <span className="sep" />
          <button
            className="profile"
            aria-label="Account"
            onClick={() => open("Your account")}
          >
            <span className="avatar">{initials}</span>
            <span className="person">
              {name}
              <small>{user.role}</small>
            </span>
            <ChevronDown size={15} />
          </button>
        </header>
        <main className="workspace">
          {cat.data ? (
            <Page
              key={page}
              user={user}
              cat={cat.data}
              go={go}
              refresh={() => {
                cat.reload();
                alerts.reload();
              }}
            />
          ) : (
            <Pending {...cat} />
          )}
        </main>
      </div>
      {modal && (
        <Modal title={modal} close={() => open("")}>
          <div className="grid gap-4">
            {modal === "Your account" ? (
              <>
                <p>
                  Signed in as <b>{name}</b> ({user.role}).
                </p>
                <Button onClick={logout}>
                  <LogOut />
                  Sign out
                </Button>
              </>
            ) : modal === "Search workspace" ? (
              <>
                <input
                  aria-label="Search pages"
                  placeholder="Search pages..."
                  value={search}
                  onChange={(e) => query(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && results.length) go(results[0][0]);
                  }}
                />
                {results.map(([k, n, Icon]) => (
                  <Button
                    className="justify-start"
                    key={k}
                    variant="ghost"
                    onClick={() => go(k)}
                  >
                    <Icon />
                    {n}
                  </Button>
                ))}
                {!results.length && <Empty>No pages found.</Empty>}
              </>
            ) : modal === "Inventory alerts" ? (
              <>
                {!alerts.data ? (
                  <Pending {...alerts} />
                ) : risk.length ? (
                  <>
                    <b>{risk.length} store items at or below reorder point</b>
                    {risk.slice(0, 5).map((r) => (
                      <div
                        key={r.sku + r.store}
                        className="flex gap-2 items-center"
                      >
                        <TriangleAlert size={16} color="#d97706" />
                        {r.name} · {r.store}
                        <b className="ml-auto">{r.units} left</b>
                      </div>
                    ))}
                  </>
                ) : (
                  <Empty>No current alerts.</Empty>
                )}
                <Button onClick={() => go("inventory")}>
                  Review inventory
                </Button>
              </>
            ) : (
              <>
                <p>
                  Sales data through {fmt(cat.data?.last || "", true)}.
                  Dashboard comparisons use the preceding period of equal
                  length. Inventory value is closing stock at cost.
                </p>
                <p>
                  Choose a category to see its products or select a store bar to
                  filter the dashboard. Click the previous period legend to
                  toggle it.
                </p>
                <p>
                  Forecasts predict daily unit demand. Inventory simulation uses
                  a rolling 30-day window. Customer segments use the full
                  purchase history.
                </p>
                <p>
                  Administrators can import data, manage analyst accounts and
                  retrain models. Sign out from your profile to switch accounts.
                </p>
              </>
            )}
          </div>
        </Modal>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
