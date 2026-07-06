import { useEffect, useRef, useState } from "react";
import { Check, ChevronLeft, XIcon } from "../lib/ui.jsx";

// Shown only if /api/destinations is unreachable.
const FALLBACK_DESTINATIONS = [
  { name: "Kathmandu", spots: 0 },
  { name: "Pokhara", spots: 0 },
  { name: "Chitwan", spots: 0 },
];
const TRENDING_COUNT = 8;

const PREFS = [
  ["Popular", "📌"], ["Museum", "🖼️"], ["Nature", "🏞️"],
  ["Foodie", "🍕"], ["History", "🏛️"], ["Shopping", "🛍️"],
];
const LODGING = [
  ["Hotel", "🛏️", "bg-violet-100"],
  ["Airbnb / Rental", "🏠", "bg-rose-100"],
  ["Staying with Friends", "👥", "bg-emerald-100"],
  ["Decide Later", "→", "bg-ios-bg"],
];

const Card = ({ className = "", children }) => (
  <div className={`bg-white rounded-2xl shadow-[0_1px_4px_rgba(0,0,0,0.04)] ${className}`}>{children}</div>
);

const GradientButton = ({ className = "", children, ...props }) => (
  <button
    {...props}
    className={`rounded-2xl bg-gradient-to-r from-[#F03A2F] to-[#FF9500] text-white font-bold shadow-lg shadow-orange-500/25 ${className}`}
  >
    {children}
  </button>
);

function DayWheel({ value, onChange }) {
  const ref = useRef(null);
  const days = Array.from({ length: 14 }, (_, i) => i + 1);
  const ITEM = 88;
  useEffect(() => {
    ref.current.scrollTop = (value - 1) * ITEM;
  }, []);
  const onScroll = () => {
    const idx = Math.round(ref.current.scrollTop / ITEM);
    const d = days[Math.max(0, Math.min(days.length - 1, idx))];
    if (d !== value) onChange(d);
  };
  return (
    <div className="relative h-[264px] mt-2">
      <div className="pointer-events-none absolute inset-x-2 top-[88px] h-[88px] rounded-2xl bg-ios-bg" />
      <div ref={ref} onScroll={onScroll} className="relative h-full overflow-y-scroll snap-y snap-mandatory no-scrollbar">
        <div style={{ height: ITEM }} />
        {days.map((d) => (
          <button
            key={d}
            onClick={() => ref.current.scrollTo({ top: (d - 1) * ITEM, behavior: "smooth" })}
            style={{ height: ITEM }}
            className={`w-full snap-center flex items-center justify-center text-6xl font-bold transition-colors ${
              d === value ? "text-gray-900" : "text-gray-300"
            }`}
          >
            {d}
          </button>
        ))}
        <div style={{ height: ITEM }} />
      </div>
    </div>
  );
}

export default function CreateTrip({ onClose, onStart }) {
  const [step, setStep] = useState("where"); // where | when | prefs | lodging | confirm
  const [dests, setDests] = useState([]);
  const [days, setDays] = useState(4);
  const [flexible, setFlexible] = useState(true);
  const [dates, setDates] = useState({ from: "", to: "" });
  const [prefs, setPrefs] = useState([]);
  const [lodging, setLodging] = useState("Decide Later");
  const [query, setQuery] = useState("");
  const [allDests, setAllDests] = useState(null); // null = loading

  useEffect(() => {
    fetch("/api/destinations")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => setAllDests(d.destinations))
      .catch(() => setAllDests(FALLBACK_DESTINATIONS));
  }, []);

  const order = ["where", "when", "prefs", "lodging", "confirm"];
  const back = () => setStep(order[Math.max(0, order.indexOf(step) - 1)]);
  const toggle = (list, setList, v) =>
    setList(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

  const effectiveDays =
    !flexible && dates.from && dates.to
      ? Math.max(1, Math.round((new Date(dates.to) - new Date(dates.from)) / 86400000) + 1)
      : days;

  const start = () => {
    const travelMonth =
      !flexible && dates.from
        ? new Date(`${dates.from}T00:00:00`).toLocaleString("en-US", { month: "long" })
        : null;
    onStart({
      destinations: dests,
      days: effectiveDays,
      interests: prefs.map((p) => p.toLowerCase()),
      travel_month: travelMonth,
      lodging_preference: lodging,
    });
  };

  const q = query.trim().toLowerCase();
  const saved = (allDests ?? []).filter((d) => dests.includes(d.name));
  const shown = q
    ? (allDests ?? []).filter((d) => d.name.toLowerCase().includes(q))
    : (allDests ?? []).filter((d) => !dests.includes(d.name)).slice(0, TRENDING_COUNT);

  const DestRow = ({ d }) => {
    const sel = dests.includes(d.name);
    return (
      <button
        onClick={() => toggle(dests, setDests, d.name)}
        className={`w-full flex items-center gap-4 rounded-xl px-3 py-3 text-left ${sel ? "bg-ios-bluebg" : "hover:bg-ios-bg"}`}
      >
        <span className="w-12 h-12 rounded-xl bg-ios-bg flex items-center justify-center text-2xl">🇳🇵</span>
        <span className="flex-1">
          <span className="block font-bold text-[17px]">{d.name}</span>
          <span className="block text-ios-gray text-[15px]">Nepal{d.spots ? ` · ${d.spots} spots` : ""}</span>
        </span>
        {sel && <Check className="w-6 h-6 text-ios-blue" />}
      </button>
    );
  };

  return (
    <div className="absolute inset-0 z-30 bg-ios-bg flex flex-col">
      {/* iOS-style nav bar */}
      <div className="relative flex items-center justify-center pt-7 pb-3 bg-ios-bg">
        {step !== "where" && (
          <button onClick={back} className="absolute left-3 p-2 text-ios-blue flex items-center font-semibold">
            <ChevronLeft /> Back
          </button>
        )}
        <h1 className="text-[17px] font-semibold">Create Trip</h1>
        <button onClick={onClose} className="absolute right-4 w-8 h-8 rounded-full bg-gray-200/80 flex items-center justify-center text-gray-500">
          <XIcon className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-4 pb-6 space-y-3 no-scrollbar">
        {/* ------- WHERE ------- */}
        {step === "where" && (
          <>
            <Card className="p-4">
              <h2 className="text-[22px] font-bold mb-3">Where?</h2>
              <div className="flex items-center gap-2.5 rounded-xl bg-ios-bg px-4 py-3 mb-4">
                <span className="text-ios-gray">🔍</span>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search places in Nepal..."
                  className="w-full outline-none text-[17px] placeholder-ios-gray bg-transparent"
                />
              </div>
              {allDests === null ? (
                <p className="text-center text-ios-gray font-medium py-6">Loading destinations…</p>
              ) : (
                <>
                  {saved.length > 0 && !q && (
                    <>
                      <div className="text-ios-gray font-semibold text-[13px] uppercase tracking-wide mb-1 px-1">Saved</div>
                      {saved.map((d) => <DestRow key={d.name} d={d} />)}
                      <div className="h-px bg-gray-100 my-3" />
                    </>
                  )}
                  <div className="text-ios-gray font-semibold text-[13px] uppercase tracking-wide mb-1 px-1">
                    {q ? `Results (${shown.length})` : "🔥 Trending"}
                  </div>
                  {shown.map((d) => <DestRow key={d.name} d={d} />)}
                  {q && shown.length === 0 && (
                    <p className="text-center text-ios-gray font-medium py-6">No destinations match "{query}"</p>
                  )}
                </>
              )}
            </Card>
            <Card className="px-4 py-4 flex items-center justify-between">
              <span className="font-bold text-[17px]">When</span>
              <button
                disabled={!dests.length}
                onClick={() => setStep("when")}
                className="font-semibold text-[17px] text-ios-blue disabled:text-gray-300"
              >
                Add dates
              </button>
            </Card>
            <Card className="px-4 py-4 flex items-center justify-between">
              <span className="font-bold text-[17px]">Preferences</span>
              <button
                disabled={!dests.length}
                onClick={() => setStep("prefs")}
                className="font-semibold text-[17px] text-ios-blue disabled:text-gray-300"
              >
                Add interests
              </button>
            </Card>
          </>
        )}

        {/* ------- WHEN ------- */}
        {step === "when" && (
          <>
            <Card className="px-4 py-4 flex items-center justify-between">
              <span className="font-bold text-[17px]">Where</span>
              <span className="text-right">
                <span className="block font-bold text-[17px]">{dests.join(", ")}</span>
                <span className="block text-ios-gray text-[15px]">Nepal</span>
              </span>
            </Card>
            <Card className="p-4">
              <h2 className="text-[22px] font-bold mb-3">When?</h2>
              <div className="flex rounded-xl bg-ios-bg p-1 mb-4">
                {["Flexible", "Specific Dates"].map((label, i) => {
                  const active = flexible === (i === 0);
                  return (
                    <button
                      key={label}
                      onClick={() => setFlexible(i === 0)}
                      className={`flex-1 py-2.5 rounded-lg font-semibold text-[15px] transition-colors ${
                        active ? "bg-white text-ios-blue shadow-sm" : "text-gray-500"
                      }`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
              {flexible ? (
                <>
                  <div className="flex items-center justify-center gap-2 text-ios-gray font-semibold">📅 Number of days</div>
                  <DayWheel value={days} onChange={setDays} />
                </>
              ) : (
                <div className="space-y-3 py-4">
                  {["from", "to"].map((k) => (
                    <label key={k} className="flex items-center justify-between rounded-xl bg-ios-bg px-4 py-3">
                      <span className="font-semibold text-gray-500 capitalize">{k}</span>
                      <input
                        type="date"
                        value={dates[k]}
                        onChange={(e) => setDates({ ...dates, [k]: e.target.value })}
                        className="outline-none font-semibold text-gray-800 bg-transparent"
                      />
                    </label>
                  ))}
                  <p className="text-center text-ios-gray font-semibold">{effectiveDays} day trip</p>
                </div>
              )}
            </Card>
            <div className="flex items-center justify-between pt-2">
              <button
                onClick={() => { setDests([]); setPrefs([]); setStep("where"); }}
                className="flex items-center gap-2 px-6 py-3.5 rounded-full bg-white text-ios-red font-bold text-[17px]"
              >
                <span className="w-6 h-6 rounded-full bg-ios-red text-white flex items-center justify-center text-xs">✕</span>
                Clear
              </button>
              <GradientButton onClick={() => setStep("prefs")} className="px-12 py-3.5 text-[17px] rounded-full">
                Next
              </GradientButton>
            </div>
          </>
        )}

        {/* ------- PREFERENCES ------- */}
        {step === "prefs" && (
          <>
            <Card className="px-4 py-4 flex items-center justify-between">
              <span className="font-bold text-[17px]">Where</span>
              <span className="font-bold text-[17px]">{dests.join(", ")}</span>
            </Card>
            <Card className="px-4 py-4 flex items-center justify-between">
              <span className="font-bold text-[17px]">When</span>
              <span className="text-right">
                <span className="block font-bold text-[17px]">{effectiveDays} Days</span>
                <span className="block text-ios-gray text-[15px]">{flexible ? "Anytime" : `${dates.from} → ${dates.to}`}</span>
              </span>
            </Card>
            <Card className="p-4">
              <h2 className="text-[22px] font-bold mb-4">Preferences</h2>
              <div className="grid grid-cols-2 gap-3">
                {PREFS.map(([label, emoji]) => {
                  const sel = prefs.includes(label);
                  return (
                    <button
                      key={label}
                      onClick={() => toggle(prefs, setPrefs, label)}
                      className={`flex items-center gap-3 rounded-xl px-3.5 py-3.5 border-2 transition-colors ${
                        sel ? "border-ios-blue bg-ios-bluebg" : "border-transparent bg-ios-bg"
                      }`}
                    >
                      <span className="w-10 h-10 rounded-lg bg-white shadow-sm flex items-center justify-center text-xl">{emoji}</span>
                      <span className="font-bold text-[16px]">{label}</span>
                    </button>
                  );
                })}
              </div>
              <div className="flex justify-center mt-5">
                <button
                  onClick={() => { setPrefs([]); setStep("lodging"); }}
                  className="px-6 py-2.5 rounded-full bg-ios-bluebg text-ios-blue font-semibold"
                >
                  ✨ Skip, Surprise me
                </button>
              </div>
            </Card>
            <div className="flex items-center justify-between pt-2">
              <button
                onClick={() => { setDests([]); setPrefs([]); setStep("where"); }}
                className="flex items-center gap-2 px-6 py-3.5 rounded-full bg-white text-ios-red font-bold text-[17px]"
              >
                <span className="w-6 h-6 rounded-full bg-ios-red text-white flex items-center justify-center text-xs">✕</span>
                Clear
              </button>
              <GradientButton onClick={() => setStep("lodging")} className="px-10 py-3.5 text-[17px] rounded-full">
                Continue
              </GradientButton>
            </div>
          </>
        )}

        {/* ------- LODGING ------- */}
        {step === "lodging" && (
          <>
            <Card className="px-4 py-4 flex items-center gap-3">
              <span className="w-7 h-7 rounded-full bg-ios-blue text-white flex items-center justify-center">
                <Check className="w-4 h-4 text-white" />
              </span>
              <span className="font-bold text-[20px]">{dests.join(", ")}</span>
            </Card>
            <Card className="p-4">
              <h2 className="text-[22px] font-bold">Where are you staying?</h2>
              <p className="text-ios-gray font-medium mb-4">Skip if you haven't decided yet</p>
              <div className="space-y-3">
                {LODGING.map(([label, emoji, tint]) => {
                  const sel = lodging === label;
                  return (
                    <button
                      key={label}
                      onClick={() => setLodging(label)}
                      className={`w-full flex items-center gap-4 rounded-xl px-4 py-3.5 border-2 bg-white shadow-sm ${
                        sel ? "border-ios-blue" : "border-gray-100"
                      }`}
                    >
                      <span className={`w-11 h-11 rounded-lg ${tint} flex items-center justify-center text-xl`}>{emoji}</span>
                      <span className={`font-bold text-[17px] ${label === "Decide Later" ? "text-ios-gray" : ""}`}>{label}</span>
                    </button>
                  );
                })}
              </div>
            </Card>
            <GradientButton onClick={() => setStep("confirm")} className="w-full py-4 text-[19px] rounded-full">
              Continue
            </GradientButton>
          </>
        )}

        {/* ------- CONFIRM ------- */}
        {step === "confirm" && (
          <Card className="p-5">
            <h2 className="text-[28px] font-bold text-center">Let's plan your trip</h2>
            <p className="text-center text-ios-gray font-medium mt-1 mb-4">We'll suggest spots you'll love</p>
            <div className="rounded-2xl overflow-hidden relative bg-gradient-to-br from-lime-50 via-emerald-50 to-sky-100 h-80">
              <svg className="absolute inset-0 w-full h-full" viewBox="0 0 360 320">
                <path d="M0 250 Q 90 190 160 260 T 380 270 L 380 340 L 0 340 Z" fill="#cfe3f5" />
                <path
                  d="M90 70 H 210 Q 250 70 250 105 Q 250 140 210 140 H 105 Q 65 140 65 175 Q 65 210 105 210 H 250 Q 300 210 305 250"
                  stroke="#007AFF" strokeWidth="7" fill="none" strokeLinecap="round"
                />
                <circle cx="90" cy="70" r="26" fill="#007AFF" />
                <text x="90" y="79" textAnchor="middle" fill="white" fontSize="24" fontWeight="700" fontFamily="-apple-system">S</text>
                <circle cx="210" cy="70" r="20" fill="white" stroke="#007AFF" strokeWidth="5" />
                <text x="210" y="77" textAnchor="middle" fill="#007AFF" fontSize="18" fontWeight="700" fontFamily="-apple-system">1</text>
                <circle cx="65" cy="175" r="20" fill="white" stroke="#007AFF" strokeWidth="5" />
                <text x="65" y="182" textAnchor="middle" fill="#007AFF" fontSize="18" fontWeight="700" fontFamily="-apple-system">2</text>
                <circle cx="305" cy="252" r="24" fill="#007AFF" />
                <text x="305" y="260" textAnchor="middle" fontSize="16">🏳️</text>
              </svg>
              <div className="absolute top-[88px] left-[38%] bg-white rounded-xl shadow px-3 py-2 flex items-center gap-2">
                <span className="text-xl">🛕</span>
                <span className="font-bold text-[15px]">Swayambhunath</span>
              </div>
              <div className="absolute top-[178px] left-[26%] bg-white rounded-xl shadow px-3 py-2 flex items-center gap-2">
                <span className="text-xl">🌊</span>
                <span className="font-bold text-[15px]">Phewa Lake</span>
              </div>
              <div className="absolute bottom-8 left-[24%] bg-ios-blue text-white rounded-full px-5 py-2 font-bold text-[16px]">
                Day 1 • 12km
              </div>
            </div>
            <GradientButton onClick={start} className="w-full mt-5 py-4 text-[19px] rounded-full">
              ✨ Yes, plan it for me!
            </GradientButton>
            <button onClick={onClose} className="w-full mt-3 py-4 rounded-full bg-ios-bg font-bold text-[17px] text-gray-700">
              No, I'll set-up manually
            </button>
          </Card>
        )}
      </div>
    </div>
  );
}
