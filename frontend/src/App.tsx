import { useEffect, useRef, useState } from "react";
import * as echarts from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import * as Dialog from "@radix-ui/react-dialog";
import {
  LayoutDashboard,
  BarChart3,
  ShoppingBag,
  PackagePlus,
  Boxes,
  Sparkles,
  ChevronRight,
  Plus,
  RotateCcw,
  X,
  ArrowUpRight,
  CircleHelp,
  Menu,
} from "lucide-react";

echarts.use([
  LineChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);

function kopecks(text: string) {
  if (!/^\d+(?:[.,]\d{1,2})?$/.test(text))
    throw new Error("Укажите сумму в рублях с точностью до копейки.");
  const [whole, fraction = ""] = text.split(/[.,]/);
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}

type Metrics = {
  revenue: number;
  cogs: number;
  expenses: number;
  profit: number;
  qty: number;
  margin_pct: number | null;
  commission: number;
  logistics: number;
  advertising: number;
};
type Sale = Metrics & {
  id: number;
  day: string;
  name: string;
  marketplace: string;
  allocations: {
    batch_id: number;
    day: string;
    qty: number;
    unit_cost_kop: number;
  }[];
};
type Report = {
  version: number;
  products: { id: number; name: string; sku: string }[];
  totals: Metrics;
  previous: Metrics;
  stock_value: number;
  stock_qty: number;
  daily: (Metrics & { day: string })[];
  by_product: (Metrics & { product: number; name: string })[];
  by_marketplace: (Metrics & { marketplace: string })[];
  sales: Sale[];
  batches: {
    id: number;
    day: string;
    name: string;
    qty: number;
    unit_cost_kop: number;
    remaining_qty: number;
  }[];
  inventory: {
    product: number;
    name: string;
    qty: number;
    value: number;
    days_left: number | null;
  }[];
  insights: { title: string; detail: string; tone: string }[];
};
const money = (n: number | undefined) =>
  n == null
    ? "—"
    : new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(
        n / 100,
      ) + " ₽";
function UnitEconomics({ products }: { products: Report["by_product"] }) {
  return (
    <section
      className="card unit-economics"
      aria-labelledby="unit-economics-title"
    >
      <h2 id="unit-economics-title">Юнит-экономика</h2>
      <p>
        Каждая полоса показывает структуру цены одной проданной единицы. Суммы
        усреднены за выбранный период.
      </p>
      {products.length === 0 && <p>Нет продаж за выбранный период</p>}
      {products.map((product) => {
        if (!product.qty)
          return (
            <div className="unit-product" key={product.product}>
              <h3>{product.name}</h3>
              <p>Нет проданных единиц для расчёта</p>
            </div>
          );
        const other =
          product.expenses -
          product.commission -
          product.logistics -
          product.advertising;
        const parts = [
          { label: "Себестоимость", value: product.cogs, color: "#303a49" },
          { label: "Комиссия", value: product.commission, color: "#e9a277" },
          { label: "Логистика", value: product.logistics, color: "#e8c19f" },
          { label: "Реклама", value: product.advertising, color: "#aebac7" },
          ...(other
            ? [{ label: "Другие расходы", value: other, color: "#c6ccd4" }]
            : []),
          {
            label: product.profit < 0 ? "Убыток" : "Прибыль",
            value: product.profit,
            color: product.profit < 0 ? "#c34837" : "#f47b36",
          },
        ];
        const scale = Math.max(
          product.revenue,
          product.cogs + product.expenses,
          0,
        );
        return (
          <div className="unit-product" key={product.product}>
            <div className="unit-heading">
              <h3>{product.name}</h3>
              <span>
                Цена за единицу <b>{money(product.revenue / product.qty)}</b>
              </span>
            </div>
            <div className="unit-bar" aria-hidden="true">
              {parts
                .filter((part) => part.value > 0)
                .map((part) => (
                  <span
                    key={part.label}
                    style={{
                      width: `${scale ? (part.value / scale) * 100 : 0}%`,
                      background: part.color,
                    }}
                  />
                ))}
              {product.profit < 0 && scale > 0 && (
                <i style={{ left: `${(product.revenue / scale) * 100}%` }} />
              )}
            </div>
            <div className="unit-legend">
              {parts.map((part) => (
                <div key={part.label}>
                  <span>
                    <i style={{ background: part.color }} />
                    {part.label}
                  </span>
                  <b>{money(part.value / product.qty)}</b>
                </div>
              ))}
            </div>
            {product.profit < 0 && (
              <p className="unit-note">
                Метка показывает цену продажи. Правее неё — часть затрат,
                которую цена не покрывает.
              </p>
            )}
          </div>
        );
      })}
    </section>
  );
}
function comparison(key: string, report: Report, fallback: string) {
  if (key === "stock") return fallback;
  if (key === "margin") {
    const current = report.totals.margin_pct,
      base = report.previous.margin_pct;
    if (current == null || base == null) return fallback;
    return (
      (current > base ? "+" : "") +
      (current - base).toFixed(2).replace(".", ",") +
      " п. п. к прошлому периоду"
    );
  }
  const field = key as "revenue" | "profit" | "cogs" | "expenses";
  const base = report.previous[field];
  if (!base) return fallback;
  const delta = report.totals[field] - base;
  return (
    (delta > 0 ? "+" : "") +
    money(delta) +
    " · " +
    ((delta / Math.abs(base)) * 100).toFixed(1).replace(".", ",") +
    " % к прошлому периоду"
  );
}
const date = (d: string) => (d ? d.split("-").reverse().join(".") : "—");
const sections = [
  ["Обзор", LayoutDashboard],
  ["Аналитика", BarChart3],
  ["Продажи", ShoppingBag],
  ["Закупки", PackagePlus],
  ["Остатки", Boxes],
  ["ИИ-аналитик", Sparkles],
] as const;
function csrfToken() {
  const prefix = "csrftoken=";
  return document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith(prefix))
    ?.slice(prefix.length);
}
async function request(url: string, options?: RequestInit) {
  const headers = new Headers(options?.headers);
  const method = (options?.method || "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const token = csrfToken();
    if (token) headers.set("X-CSRFToken", token);
  }
  const r = await fetch(url, { ...options, headers });
  if (r.status === 401) {
    window.location.assign("/login/");
    throw new Error("Требуется вход");
  }
  const data = await r.json();
  if (!r.ok)
    throw new Error(
      Array.isArray(data.detail)
        ? "Проверьте значения полей формы."
        : typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail),
    );
  return data;
}
function Chart({ data }: { data: Report["daily"] }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current) return;
    const c = echarts.init(el.current);
    c.setOption({
      tooltip: { trigger: "axis", valueFormatter: (v: number) => money(v) },
      grid: { left: 55, right: 15, top: 25, bottom: 35 },
      legend: { bottom: 0, icon: "circle", itemWidth: 8 },
      xAxis: {
        type: "category",
        data: data.map((x) => date(x.day).slice(0, 5)),
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: "#9a9da3" },
      },
      yAxis: {
        type: "value",
        axisLabel: {
          color: "#9a9da3",
          formatter: (v: number) => `${v / 100} ₽`,
        },
        splitLine: { lineStyle: { color: "#f0f1f3" } },
      },
      series: [
        {
          name: "Выручка",
          type: "line",
          smooth: true,
          symbol: data.length < 8 ? "circle" : "none",
          data: data.map((x) => x.revenue),
          lineStyle: { color: "#f47b36", width: 3 },
          itemStyle: { color: "#f47b36" },
          areaStyle: { color: "rgba(244,123,54,.08)" },
        },
        {
          name: "Прибыль",
          type: "line",
          smooth: true,
          symbol: data.length < 8 ? "circle" : "none",
          data: data.map((x) => x.profit),
          lineStyle: { color: "#424b5a", width: 2 },
          itemStyle: { color: "#424b5a" },
        },
      ],
    });
    const observer = new ResizeObserver(() => c.resize());
    observer.observe(el.current);
    return () => {
      observer.disconnect();
      c.dispose();
    };
  }, [data]);
  return <div ref={el} className="chart" />;
}
function App() {
  const [session, setSession] = useState<{ enabled: boolean; username?: string }>({
    enabled: false,
  });
  useEffect(() => {
    request("/api/session").then(setSession).catch(() => {});
  }, []);
  const [section, setSection] = useState("Обзор"),
    [dataset, setDataset] = useState("1"),
    [start, setStart] = useState("2026-12-01"),
    [end, setEnd] = useState("2026-12-07"),
    [product, setProduct] = useState(""),
    [marketplace, setMarketplace] = useState(""),
    [report, setReport] = useState<Report | null>(null),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true),
    [modal, setModal] = useState(""),
    [selected, setSelected] = useState<Sale | null>(null),
    [mobile, setMobile] = useState(false),
    [question, setQuestion] = useState(""),
    [answer, setAnswer] = useState(""),
    [collapsed, setCollapsed] = useState(false),
    [panel, setPanel] = useState(false),
    [brief, setBrief] = useState(""),
    [sources, setSources] = useState<number[]>([]),
    [preview, setPreview] = useState<{
      cogs: number;
      profit: number;
      stock_qty: number;
    } | null>(null);
  const [form, setForm] = useState({
    product: "",
    day: "2026-12-07",
    qty: "1",
    unit_cost: "0",
    unit_price: "0",
    marketplace: "Ozon",
    commission: "0",
    logistics: "0",
    advertising: "0",
  });
  const [revision, refresh] = useState(0);
  const [mode, setMode] = useState("");
  const [pending, setPending] = useState(false);
  const activeQuestion = useRef(0);
  const previewVersion = useRef(0);
  const load = () => refresh((n) => n + 1);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setReport(null);
    if (!start || !end) {
      setLoading(false);
      setError("Укажите обе даты");
      return;
    }
    setBrief("");
    setAnswer("");
    setQuestion("");
    setSources([]);
    setError("");
    activeQuestion.current++;
    const query = new URLSearchParams({
      dataset,
      start,
      end,
      ...(product ? { product } : {}),
      ...(marketplace ? { marketplace } : {}),
    });
    request("/api/reports/summary?" + query)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((e) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    request("/api/assistant/brief?" + query)
      .then((data) => {
        if (active)
          setBrief(
            data.answer + (data.mode === "fallback" ? " " + data.reason : ""),
          );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [dataset, start, end, product, marketplace, revision]);
  const setField = (key: string, value: string) => {
    previewVersion.current++;
    setPreview(null);
    setForm((f) => ({ ...f, [key]: value }));
  };
  const payload = () => ({
    dataset: +dataset,
    product: +form.product,
    day: form.day,
    qty: +form.qty,
    ...(modal === "batch"
      ? { unit_cost_kop: kopecks(form.unit_cost) }
      : {
          marketplace: form.marketplace,
          unit_price_kop: kopecks(form.unit_price),
          commission_kop: kopecks(form.commission),
          logistics_kop: kopecks(form.logistics),
          advertising_kop: kopecks(form.advertising),
        }),
  });
  const post = async (path: string, body: unknown) =>
    request(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  const save = async () => {
    setPending(true);
    try {
      await post(
        "/api/" + (modal === "batch" ? "batches" : "sales"),
        payload(),
      );
      setModal("");
      setError("");
      previewVersion.current++;
      setPreview(null);
      load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  };
  const ask = async (q: string) => {
    const id = ++activeQuestion.current;
    setQuestion(q);
    setAnswer("");
    try {
      const a = await post("/api/assistant/ask", {
        dataset: +dataset,
        start,
        end,
        ...(product ? { product: +product } : {}),
        ...(marketplace ? { marketplace } : {}),
        question: q,
      });
      if (id !== activeQuestion.current) return;
      setMode(
        a.mode === "live"
          ? "OpenRouter"
          : a.mode === "demo"
            ? "Деморежим · локальный расчёт"
            : a.reason,
      );
      setAnswer(a.answer);
      setSources(a.sources || []);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const t = report?.totals;
  const openForm = (type: string) => {
    previewVersion.current++;
    setPreview(null);
    setForm(() => ({
      qty: "1",
      unit_cost: "0",
      unit_price: "0",
      commission: "0",
      logistics: "0",
      advertising: "0",
      marketplace: marketplace || "Ozon",
      product: product || String(report?.products[0]?.id || ""),
      day: end,
    }));
    setError("");
    setModal(type);
  };
  return (
    <div className={collapsed ? "shell collapsed" : "shell"}>
      <aside className={mobile ? "sidebar open" : "sidebar"}>
        <div className="brand">
          <div className="brandmark">
            m<span>.</span>
          </div>
          <div>
            market<span>pulse</span>
            <small>АНАЛИТИКА ПРОДАЖ</small>
          </div>
        </div>
        <button
          className="collapse-toggle"
          aria-label={collapsed ? "Развернуть меню" : "Свернуть меню"}
          onClick={() => setCollapsed(!collapsed)}
        >
          <Menu size={17} />
        </button>
        <div className="nav-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <nav>
          {sections.map(([name, Icon]) => (
            <button
              key={name}
              className={section === name ? "active" : ""}
              onClick={() => {
                setSection(name);
                setMobile(false);
              }}
            >
              <Icon size={19} />
              <span className="nav-text">{name}</span>
              {section === name && (
                <ChevronRight size={15} className="nav-arrow" />
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="demo-dot" /> Демо-пространство{" "}
          <small>Локальные данные</small>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile-menu"
            aria-label="Меню"
            onClick={() => setMobile(!mobile)}
          >
            <Menu />
          </button>
          <div className="breadcrumbs">
            Рабочее пространство <ChevronRight size={14} />{" "}
            <strong>{section}</strong>
          </div>
          <div className="header-right">
            <span className="status">
              <i /> Данные обновлены
            </span>
            <div className="avatar">{session.username?.[0]?.toUpperCase() || "М"}</div>
            <span className="profile">
              {session.username || "Менеджер"}
              {!session.enabled && <small>Администратор</small>}
            </span>
            {session.enabled && (
              <form action="/logout/" method="post">
                <input
                  type="hidden"
                  name="csrfmiddlewaretoken"
                  value={csrfToken() || ""}
                />
                <button className="logout" type="submit">Выйти</button>
              </form>
            )}
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">ВАШ БИЗНЕС В ЦИФРАХ</div>
              <h1>{section}</h1>
              <p>
                {section === "Обзор"
                  ? "Главные показатели продаж и прибыли в одном месте"
                  : section === "Аналитика"
                    ? "Сравнивайте результаты товаров и площадок"
                    : section === "Продажи"
                      ? "Операции и расходы по каждой продаже"
                      : section === "Закупки"
                        ? "Поступления товаров и стоимость партий"
                        : section === "Остатки"
                          ? "Стоимость и количество товаров на складе"
                          : "Ответы на вопросы о вашем бизнесе"}
              </p>
            </div>
            <div className="heading-actions">
              <button
                className="button ghost"
                onClick={() => setModal("reset")}
              >
                <RotateCcw size={16} /> Сбросить данные
              </button>
              <button
                className="button primary"
                onClick={() =>
                  openForm(section === "Закупки" ? "batch" : "sale")
                }
              >
                <Plus size={17} />{" "}
                {section === "Закупки"
                  ? "Добавить закупку"
                  : "Добавить продажу"}
              </button>
            </div>
          </div>
          <div className="filters">
            <label>
              Набор данных
              <select
                value={dataset}
                onChange={(e) => {
                  setDataset(e.target.value);
                  setMarketplace("");
                  setProduct("");
                  setStart(
                    e.target.value === "1" ? "2026-12-01" : "2026-06-08",
                  );
                  setEnd("2026-12-07");
                }}
              >
                <option value="1">Данные задания</option>
                <option value="2">Демо · 6 месяцев</option>
              </select>
            </label>
            <label>
              С{" "}
              <input
                type="date"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label>
              По{" "}
              <input
                type="date"
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
            <label>
              Товар
              <select
                value={product}
                onChange={(e) => setProduct(e.target.value)}
              >
                <option value="">Все товары</option>
                {report?.products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Площадка
              <select
                value={marketplace}
                onChange={(e) => setMarketplace(e.target.value)}
              >
                <option value="">Все площадки</option>
                <option value="Ozon">Ozon</option>
                <option value="WB">Wildberries</option>
              </select>
            </label>
          </div>
          {error && (
            <div className="error" role="alert">
              {error}
              <button onClick={() => setError("")} aria-label="Закрыть">
                ×
              </button>
            </div>
          )}
          {loading && !report ? (
            <div className="empty">Загружаем данные…</div>
          ) : (
            report && (
              <>
                {section === "Обзор" && (
                  <>
                    <div className="section-title">
                      <div>
                        <h2>Показатели за период</h2>
                        <p>
                          {date(start)} — {date(end)} · Нажмите на показатель
                          для детализации
                        </p>
                      </div>
                      <span className="live-badge">
                        <i /> Актуально
                      </span>
                    </div>
                    <div className="metrics">
                      {[
                        [
                          "Прибыль",
                          money(t?.profit),
                          "После расходов и себестоимости",
                          "profit",
                        ],
                        [
                          "Маржинальность",
                          t?.margin_pct == null
                            ? "—"
                            : `${t.margin_pct.toFixed(2).replace(".", ",")} %`,
                          "Доля прибыли в выручке",
                          "margin",
                        ],
                        [
                          "Выручка",
                          money(t?.revenue),
                          "Сумма продаж за период",
                          "revenue",
                        ],
                        [
                          "Себестоимость FIFO",
                          money(t?.cogs),
                          "Стоимость проданных товаров",
                          "cogs",
                        ],
                        [
                          "Расходы",
                          money(t?.expenses),
                          "Комиссия, логистика и реклама",
                          "expenses",
                        ],
                        [
                          "Стоимость запаса",
                          money(report.stock_value),
                          `${report.stock_qty} шт. на конец периода`,
                          "stock",
                        ],
                      ].map(([label, value, description, key]) => (
                        <button
                          className={
                            "metric " + (key === "profit" ? "featured" : "")
                          }
                          key={key}
                          onClick={() => setModal(key)}
                        >
                          <div className="metric-top">
                            {label}
                            <ArrowUpRight size={17} />
                          </div>
                          <div className="metric-value">{value}</div>
                          <div className="metric-note">
                            {comparison(key, report, description)}
                          </div>
                        </button>
                      ))}
                    </div>
                    <div className="dashboard-grid">
                      <div className="card chart-card">
                        <div className="card-heading">
                          <div>
                            <h2>Динамика продаж</h2>
                            <p>Выручка и прибыль за выбранный период</p>
                          </div>
                          <span className="pill">По дням</span>
                        </div>
                        <Chart data={report.daily} />
                      </div>
                      <div className="card breakdown">
                        <div className="card-heading">
                          <div>
                            <h2>Структура выручки</h2>
                            <p>Как формируется результат</p>
                          </div>
                          <CircleHelp size={17} />
                        </div>
                        <div className="breakdown-total">
                          {money(t?.revenue)}
                          <small>Выручка за период</small>
                        </div>
                        <div className="stack">
                          <span
                            style={{
                              width: `${t?.revenue ? Math.max(0, (t.cogs / t.revenue) * 100) : 0}%`,
                              background: "#303a49",
                            }}
                          />
                          <span
                            style={{
                              width: `${t?.revenue ? Math.max(0, (t.expenses / t.revenue) * 100) : 0}%`,
                              background: "#f7b487",
                            }}
                          />
                          <span
                            style={{
                              width: `${t?.revenue ? Math.max(0, (t.profit / t.revenue) * 100) : 0}%`,
                              background: "#f47b36",
                            }}
                          />
                        </div>
                        {[
                          ["Себестоимость", t?.cogs, "#303a49"],
                          ["Расходы", t?.expenses, "#f7b487"],
                          ["Прибыль", t?.profit, "#f47b36"],
                        ].map(([label, val, color]) => (
                          <div className="break-row" key={String(label)}>
                            <span>
                              <i style={{ background: String(color) }} />
                              {label}
                            </span>
                            <b>{money(val as number)}</b>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div className="card insight-card">
                      <div className="insight-icon">
                        <Sparkles size={20} />
                      </div>
                      <div>
                        <h2>Утренняя сводка</h2>
                        <p>
                          {brief ||
                            report.insights[0]?.detail ||
                            "Данные за выбранный период готовы к анализу."}
                        </p>
                      </div>
                      <button
                        className="text-button"
                        onClick={() => setPanel(true)}
                      >
                        Спросить аналитика <ChevronRight size={16} />
                      </button>
                    </div>
                  </>
                )}
                {section === "Аналитика" && (
                  <div className="two-columns">
                    <UnitEconomics products={report.by_product} />
                    <div className="card">
                      <h2>По площадкам</h2>
                      <p>Результаты продаж за период</p>
                      <Table
                        headers={["Площадка", "Выручка", "Прибыль", "Маржа"]}
                        rows={report.by_marketplace.map((x) => [
                          x.marketplace === "WB"
                            ? "Wildberries"
                            : x.marketplace,
                          money(x.revenue),
                          money(x.profit),
                          x.margin_pct == null
                            ? "—"
                            : x.margin_pct.toFixed(2) + " %",
                        ])}
                      />
                    </div>
                    <div className="card">
                      <h2>По товарам</h2>
                      <p>Прибыль на единицу — общая прибыль / количество</p>
                      <Table
                        headers={["Товар", "Продано", "Прибыль", "На единицу"]}
                        rows={report.by_product.map((x) => [
                          x.name,
                          String(x.qty),
                          money(x.profit),
                          x.qty ? money(x.profit / x.qty) : "—",
                        ])}
                      />
                    </div>
                    {report.insights.map((i, n) => (
                      <div className="card" key={n}>
                        <h2>{i.title}</h2>
                        <p>{i.detail}</p>
                      </div>
                    ))}
                  </div>
                )}
                {section === "Продажи" && (
                  <div className="card">
                    <div className="card-heading">
                      <div>
                        <h2>Все продажи</h2>
                        <p>
                          Нажмите на операцию, чтобы увидеть расходы и партии
                          FIFO
                        </p>
                      </div>
                      <span className="pill">
                        {report.sales.length} операций
                      </span>
                    </div>
                    <Table
                      headers={[
                        "Дата",
                        "Товар",
                        "Площадка",
                        "Кол-во",
                        "Выручка",
                        "Расходы",
                        "Прибыль",
                        "",
                      ]}
                      rows={report.sales.map((s) => [
                        date(s.day),
                        s.name,
                        s.marketplace,
                        String(s.qty),
                        money(s.revenue),
                        money(s.expenses),
                        money(s.profit),
                        "→",
                      ])}
                      onRow={(i) => {
                        setSelected(report.sales[i]);
                        setModal("saleDetail");
                      }}
                    />
                  </div>
                )}
                {section === "Закупки" && (
                  <div className="card">
                    <h2>Партии товаров</h2>
                    <p>Поступления за выбранный период</p>
                    <Table
                      headers={[
                        "Дата",
                        "Товар",
                        "Количество",
                        "Цена за единицу",
                        "Осталось",
                      ]}
                      rows={report.batches
                        .filter((b) => b.day >= start)
                        .map((b) => [
                          date(b.day),
                          b.name,
                          String(b.qty),
                          money(b.unit_cost_kop),
                          String(b.remaining_qty),
                        ])}
                    />
                  </div>
                )}
                {section === "Остатки" && (
                  <div className="card">
                    <h2>Остатки на {date(end)}</h2>
                    <p>
                      Стоимость рассчитана по оставшимся партиям FIFO. Фильтр
                      площадки не влияет на общий склад.
                    </p>
                    <Table
                      headers={[
                        "Товар",
                        "Количество",
                        "Стоимость",
                        "Запас в днях",
                      ]}
                      rows={report.inventory.map((i) => [
                        i.name,
                        String(i.qty),
                        money(i.value),
                        i.days_left == null ? "—" : i.days_left.toFixed(1),
                      ])}
                    />
                  </div>
                )}
                {section === "ИИ-аналитик" && (
                  <div className="card assistant">
                    <div className="assistant-symbol">
                      <Sparkles />
                    </div>
                    <h2>Спросите о вашем бизнесе</h2>
                    <p>
                      Помогу разобраться в показателях выбранного периода и
                      найти точки роста.
                    </p>
                    <div className="suggestions">
                      {[
                        "Какая прибыль за период?",
                        "Из чего состоят расходы?",
                        "Что с остатками?",
                        "Сравни площадки",
                      ].map((q) => (
                        <button key={q} onClick={() => ask(q)}>
                          {q} ↗
                        </button>
                      ))}
                    </div>
                    {answer && (
                      <div className="answer">
                        <strong>{mode}</strong>
                        <p>{answer}</p>
                        {sources.map((id) => (
                          <button
                            className="source-link"
                            key={id}
                            onClick={() => {
                              const sale = report.sales.find(
                                (s) => s.id === id,
                              );
                              if (sale) {
                                setSelected(sale);
                                setModal("saleDetail");
                              }
                            }}
                          >
                            Продажа #{id} ↗
                          </button>
                        ))}
                      </div>
                    )}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (question.trim()) ask(question);
                      }}
                    >
                      <input
                        placeholder="Задайте вопрос о продажах..."
                        value={question}
                        onChange={(e) => setQuestion(e.target.value)}
                      />
                      <button className="button primary">Отправить</button>
                    </form>
                  </div>
                )}
              </>
            )
          )}
          {panel && (
            <aside className="assistant-panel" aria-label="Панель ИИ-аналитика">
              <button
                className="close"
                aria-label="Закрыть панель"
                onClick={() => setPanel(false)}
              >
                <X size={20} />
              </button>
              <div className="assistant-symbol">
                <Sparkles />
              </div>
              <h2>ИИ-аналитик</h2>
              <p>Задайте вопрос о данных с текущими фильтрами.</p>
              <div className="suggestions">
                {[
                  "Какая прибыль за период?",
                  "Из чего состоят расходы?",
                  "Что с остатками?",
                  "Сравни площадки",
                ].map((q) => (
                  <button key={q} onClick={() => ask(q)}>
                    {q} ↗
                  </button>
                ))}
              </div>
              {answer && (
                <div className="answer">
                  <strong>{mode}</strong>
                  <p>{answer}</p>
                  {sources.map((id) => (
                    <button
                      className="source-link"
                      key={id}
                      onClick={() => {
                        const sale = report?.sales.find((s) => s.id === id);
                        if (sale) {
                          setSelected(sale);
                          setModal("saleDetail");
                        }
                      }}
                    >
                      Продажа #{id} ↗
                    </button>
                  ))}
                </div>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (question.trim()) ask(question);
                }}
              >
                <input
                  placeholder="Задайте вопрос..."
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
                <button className="button primary">Отправить</button>
              </form>
            </aside>
          )}
          <footer>
            MARKET PULSE <span>Управленческая аналитика · Демо-данные</span>
          </footer>
        </div>
      </main>
      <Dialog.Root
        open={!!modal}
        onOpenChange={(open) => {
          if (!open) setModal("");
        }}
      >
        <Dialog.Portal>
          <Dialog.Overlay className="overlay" />
          <Dialog.Content className="dialog" aria-describedby={undefined}>
            <Dialog.Title className="sr-only">Детали и действия</Dialog.Title>
            <Dialog.Close className="close" aria-label="Закрыть">
              <X size={20} />
            </Dialog.Close>
            {modal === "reset" ? (
              <>
                <h2>Сбросить набор данных?</h2>
                <p>
                  Все изменения выбранного набора будут заменены исходными
                  демонстрационными данными.
                </p>
                <div className="dialog-actions">
                  <button className="button ghost" onClick={() => setModal("")}>
                    Отмена
                  </button>
                  <button
                    className="button primary"
                    onClick={async () => {
                      try {
                        await post(`/api/datasets/${dataset}/reset`, {});
                        setModal("");
                        load();
                      } catch (e) {
                        setError((e as Error).message);
                      }
                    }}
                  >
                    Сбросить
                  </button>
                </div>
              </>
            ) : modal === "batch" || modal === "sale" ? (
              <>
                <h2>
                  {modal === "batch" ? "Новое поступление" : "Новая продажа"}
                </h2>
                <p>Укажите данные операции. Суммы вводятся в рублях.</p>
                <div className="form-grid">
                  <label>
                    Товар
                    <select
                      value={form.product}
                      onChange={(e) => setField("product", e.target.value)}
                    >
                      {report?.products.map((p) => (
                        <option value={p.id} key={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Дата
                    <input
                      type="date"
                      value={form.day}
                      onChange={(e) => setField("day", e.target.value)}
                    />
                  </label>
                  <label>
                    Количество
                    <input
                      type="number"
                      min="1"
                      value={form.qty}
                      onChange={(e) => setField("qty", e.target.value)}
                    />
                  </label>
                  {modal === "sale" && (
                    <label>
                      Площадка
                      <select
                        value={form.marketplace}
                        onChange={(e) =>
                          setField("marketplace", e.target.value)
                        }
                      >
                        <option>Ozon</option>
                        <option value="WB">Wildberries</option>
                      </select>
                    </label>
                  )}
                  {(modal === "batch"
                    ? [["unit_cost", "Цена закупки за единицу"]]
                    : [
                        ["unit_price", "Цена продажи за единицу"],
                        ["commission", "Комиссия"],
                        ["logistics", "Логистика"],
                        ["advertising", "Реклама"],
                      ]
                  ).map(([key, label]) => (
                    <label key={key}>
                      {label}, ₽
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={form[key as keyof typeof form]}
                        onChange={(e) => setField(key, e.target.value)}
                      />
                    </label>
                  ))}
                </div>
                {preview && (
                  <div className="preview">
                    Себестоимость: {money(preview.cogs)} · Прибыль:{" "}
                    {money(preview.profit)} · Остаток: {preview.stock_qty} шт.
                  </div>
                )}
                {error && <p className="error">{error}</p>}
                <div className="dialog-actions">
                  {modal === "sale" && (
                    <button
                      className="button ghost"
                      onClick={async () => {
                        try {
                          const current = ++previewVersion.current;
                          const result = await post(
                            "/api/sales/preview",
                            payload(),
                          );
                          if (current !== previewVersion.current) return;
                          setPreview(result);
                          setError("");
                        } catch (e) {
                          setError((e as Error).message);
                        }
                      }}
                    >
                      Рассчитать
                    </button>
                  )}
                  <button
                    className="button primary"
                    disabled={pending}
                    onClick={save}
                  >
                    Сохранить
                  </button>
                </div>
              </>
            ) : modal === "saleDetail" && selected ? (
              <>
                <h2>Продажа #{selected.id}</h2>
                <p>
                  {date(selected.day)} · {selected.name} ·{" "}
                  {selected.marketplace}
                </p>
                <div className="detail-list">
                  {[
                    ["Выручка", selected.revenue],
                    ["Себестоимость FIFO", selected.cogs],
                    ["Комиссия", selected.commission],
                    ["Логистика", selected.logistics],
                    ["Реклама", selected.advertising],
                    ["Прибыль", selected.profit],
                  ].map(([k, v]) => (
                    <div key={String(k)}>
                      <span>{k}</span>
                      <strong>{money(v as number)}</strong>
                    </div>
                  ))}
                </div>
                <h3>Списано из партий</h3>
                {selected.allocations.map((a) => (
                  <div className="allocation" key={a.batch_id}>
                    Партия #{a.batch_id} от {date(a.day)}{" "}
                    <strong>
                      {a.qty} × {money(a.unit_cost_kop)}
                    </strong>
                  </div>
                ))}
              </>
            ) : (
              <>
                <h2>
                  {modal === "profit"
                    ? "Прибыль"
                    : modal === "margin"
                      ? "Маржинальность"
                      : modal === "revenue"
                        ? "Выручка"
                        : modal === "cogs"
                          ? "Себестоимость FIFO"
                          : modal === "expenses"
                            ? "Расходы"
                            : "Стоимость запаса"}
                </h2>
                <p>
                  {modal === "profit"
                    ? "Выручка − себестоимость FIFO − расходы"
                    : modal === "margin"
                      ? "Прибыль / выручка × 100%. При нулевой выручке показатель не определяется."
                      : modal === "revenue"
                        ? "Количество проданных товаров × цена продажи"
                        : modal === "cogs"
                          ? "Сумма количества списанных единиц × стоимость закупочной партии по FIFO."
                          : modal === "expenses"
                            ? "Комиссия + логистика + реклама по продажам периода."
                            : "Стоимость оставшихся единиц в закупочных партиях на конец периода."}
                </p>
                {modal === "stock" ? (
                  <>
                    <Table
                      headers={["Товар", "Количество", "Стоимость"]}
                      rows={
                        report?.inventory.map((i) => [
                          i.name,
                          String(i.qty),
                          money(i.value),
                        ]) || []
                      }
                    />
                    <h3>Партии на конец периода</h3>
                    <Table
                      headers={["Партия", "Товар", "Осталось", "Цена"]}
                      rows={
                        report?.batches.map((b) => [
                          `#${b.id} · ${date(b.day)}`,
                          b.name,
                          String(b.remaining_qty),
                          money(b.unit_cost_kop),
                        ]) || []
                      }
                    />
                    <h3>Продажи за выбранный период</h3>
                    <Table
                      headers={["Дата", "Товар", "Выручка", "Прибыль", ""]}
                      rows={
                        report?.sales.map((s) => [
                          date(s.day),
                          s.name,
                          money(s.revenue),
                          money(s.profit),
                          "→",
                        ]) || []
                      }
                      onRow={(i) => {
                        setSelected(report!.sales[i]);
                        setModal("saleDetail");
                      }}
                    />
                  </>
                ) : (
                  <Table
                    headers={["Дата", "Товар", "Выручка", "Прибыль", ""]}
                    rows={
                      report?.sales.map((s) => [
                        date(s.day),
                        s.name,
                        money(s.revenue),
                        money(s.profit),
                        "→",
                      ]) || []
                    }
                    onRow={(i) => {
                      setSelected(report!.sales[i]);
                      setModal("saleDetail");
                    }}
                  />
                )}
              </>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
function Table({
  headers,
  rows,
  onRow,
}: {
  headers: string[];
  rows: string[][];
  onRow?: (i: number) => void;
}) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {headers.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={i}
              onClick={() => onRow?.(i)}
              className={onRow ? "clickable" : ""}
            >
              {row.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && (
        <div className="empty">Нет данных за выбранный период</div>
      )}
    </div>
  );
}
export default App;
