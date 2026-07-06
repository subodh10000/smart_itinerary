import { useCallback, useRef, useState } from "react";
import CreateTrip from "./components/CreateTrip.jsx";
import Loading from "./components/Loading.jsx";
import Itinerary from "./components/Itinerary.jsx";
import { planItinerary } from "./lib/api.js";
import { Ellipsis, PhotoTile, TabIcons } from "./lib/ui.jsx";

const TABS = [
  { id: "discover", label: "Discover", Icon: TabIcons.Discover },
  { id: "explore", label: "Explore", Icon: TabIcons.Explore },
  { id: "assistant", label: "AI Assistant", Icon: TabIcons.Assistant },
  { id: "planner", label: "Trip Planner", Icon: TabIcons.Planner },
  { id: "profile", label: "Profile", Icon: TabIcons.Profile },
];

const tripTitle = (it) => {
  const locations = [...new Set(it.days.map((d) => d.location))];
  return `${it.days.length}-Day ${locations.join(" & ")} Trip`;
};
const loadTrips = () => {
  try {
    return JSON.parse(localStorage.getItem("neptou.trips")) ?? [];
  } catch {
    return [];
  }
};

export default function App() {
  const [tab, setTab] = useState("planner");
  const [view, setView] = useState("list"); // list | create | loading | itinerary
  const [trips, setTrips] = useState(loadTrips);
  const [statuses, setStatuses] = useState([]);
  const [itinerary, setItinerary] = useState(null);
  const [done, setDone] = useState(false);
  const [error, setError] = useState(null);
  const lastRequest = useRef(null);

  const saveTrips = (next) => {
    setTrips(next);
    localStorage.setItem("neptou.trips", JSON.stringify(next));
  };

  const start = useCallback(async (request) => {
    lastRequest.current = request;
    setStatuses([]);
    setItinerary(null);
    setDone(false);
    setError(null);
    setView("loading");
    try {
      const result = await planItinerary(request, (msg) => setStatuses((prev) => [...prev, msg]));
      setItinerary(result);
      setDone(true);
      const trip = {
        id: Date.now(),
        title: tripTitle(result),
        days: result.days.length,
        spots: result.days.reduce((n, d) => n + d.spots.length, 0),
        location: result.days[0]?.location ?? "Nepal",
        itinerary: result,
      };
      saveTrips([trip, ...loadTrips()]);
      setTimeout(() => setView("itinerary"), 1400);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  const openTrip = (trip) => {
    setItinerary(trip.itinerary);
    setView("itinerary");
  };
  const deleteTrip = (trip) => {
    if (window.confirm(`Delete "${trip.title}"?`)) saveTrips(trips.filter((t) => t.id !== trip.id));
  };

  return (
    <div className="min-h-dvh bg-[#dfe3e8] md:py-8 font-sans text-gray-900 antialiased">
      <div className="relative mx-auto max-w-md bg-ios-bg md:rounded-[40px] md:shadow-2xl overflow-hidden min-h-dvh md:min-h-[860px] md:h-[92vh] flex flex-col">
        {/* -------- ACTIVE TAB -------- */}
        <div className="flex-1 overflow-y-auto no-scrollbar">
          {tab === "planner" && (
            <div className="px-4 pt-12 pb-6">
              <h1 className="text-[34px] font-bold tracking-tight mb-6">Trip Planner</h1>
              <h2 className="text-[22px] font-bold mb-4">My Trips</h2>

              <div className="space-y-4">
                {trips.length === 0 && (
                  <div className="bg-white rounded-2xl px-5 py-8 text-center text-ios-gray font-medium">
                    No trips yet — create your first Nepal adventure below.
                  </div>
                )}
                {trips.map((trip) => (
                  <div key={trip.id} className="bg-white rounded-2xl p-4 flex items-center gap-4 shadow-[0_1px_4px_rgba(0,0,0,0.04)]">
                    <button onClick={() => openTrip(trip)} className="flex items-center gap-4 flex-1 text-left">
                      <PhotoTile name={trip.location + " temple"} className="w-[72px] h-[72px] rounded-xl text-3xl" />
                      <span>
                        <span className="block text-[19px] font-bold mb-1.5">{trip.title}</span>
                        <span className="flex gap-2">
                          <span className="bg-ios-bg text-gray-600 rounded-full px-3 py-1 text-[14px] font-semibold">📅 {trip.days}d</span>
                          <span className="bg-ios-bluebg text-ios-blue rounded-full px-3 py-1 text-[14px] font-semibold">📍 {trip.spots} spots</span>
                        </span>
                      </span>
                    </button>
                    <button onClick={() => deleteTrip(trip)} className="p-2">
                      <Ellipsis />
                    </button>
                  </div>
                ))}
              </div>

              <button
                onClick={() => setView("create")}
                className="w-full mt-6 py-4 rounded-2xl bg-gradient-to-r from-[#F03A2F] to-[#FF9500] text-white text-[19px] font-bold shadow-lg shadow-orange-500/25"
              >
                + &nbsp;Create New Trip
              </button>
            </div>
          )}

          {tab === "discover" && (
            <TabStub emoji="✨" title="Discover" note="Curated picks, Nepali cuisine and hidden gems live in the iOS app. On web, head to Trip Planner." />
          )}
          {tab === "explore" && (
            <TabStub emoji="🗺️" title="Explore" note="Browse the map of Nepal in the iOS app. On web, head to Trip Planner." />
          )}
          {tab === "assistant" && (
            <div className="flex flex-col items-center justify-center h-full px-8 text-center pt-24">
              <div className="w-28 h-28 rounded-full bg-gradient-to-br from-[#F03A2F] to-[#FF9500] flex items-center justify-center text-5xl shadow-xl shadow-orange-500/30">
                🙏
              </div>
              <h1 className="mt-6 text-[32px] font-bold bg-gradient-to-r from-[#F03A2F] to-[#FF9500] bg-clip-text text-transparent">Namaste!</h1>
              <p className="mt-2 text-[20px] font-bold">I'm your AI travel companion</p>
              <p className="mt-3 text-ios-gray leading-relaxed">
                Ask me anything about Nepal – translations, recommendations, cultural tips, or travel advice.
              </p>
              <p className="mt-8 text-sm font-semibold text-ios-gray bg-white rounded-full px-4 py-2">Available in the iOS app</p>
            </div>
          )}
          {tab === "profile" && (
            <div className="px-4 pt-12">
              <h1 className="text-[34px] font-bold tracking-tight mb-6">Profile</h1>
              <div className="bg-white rounded-2xl p-5 flex items-center gap-4">
                <div className="w-20 h-20 rounded-full bg-gradient-to-br from-[#F03A2F] to-[#FF9500] flex items-center justify-center text-3xl">👤</div>
                <div>
                  <div className="text-[24px] font-bold">Traveler</div>
                  <span className="inline-block mt-1 bg-ios-bluebg text-ios-blue rounded-full px-3 py-1 text-sm font-semibold">✦ Mixed</span>
                </div>
              </div>
              <h2 className="text-[22px] font-bold mt-8 mb-3">About Neptou</h2>
              <div className="bg-white rounded-2xl p-5">
                <div className="flex items-center gap-3 mb-3">
                  <span className="text-3xl text-ios-blue">🌐</span>
                  <span className="text-[24px] font-bold">Neptou</span>
                </div>
                <p className="text-gray-500 leading-relaxed">
                  Your ultimate guide to discover Nepal's hidden gems, vibrant culture, and thrilling adventures — all in one place.
                </p>
              </div>
            </div>
          )}
        </div>

        {/* -------- TAB BAR -------- */}
        <div className="shrink-0 bg-white/95 backdrop-blur border-t border-gray-200 px-2 pt-2 pb-4 flex">
          {TABS.map(({ id, label, Icon }) => (
            <button key={id} onClick={() => { setTab(id); setView("list"); }} className="flex-1 flex flex-col items-center gap-1">
              <Icon className={`w-7 h-7 ${tab === id ? "text-ios-blue" : "text-ios-gray"}`} />
              <span className={`text-[11px] font-medium ${tab === id ? "text-ios-blue" : "text-ios-gray"}`}>{label}</span>
            </button>
          ))}
        </div>

        {/* -------- OVERLAYS (Trip Planner flow) -------- */}
        {view === "create" && <CreateTrip onClose={() => setView("list")} onStart={start} />}
        {view === "loading" && (
          <Loading
            statuses={statuses}
            done={done}
            error={error}
            onRetry={() => start(lastRequest.current)}
            onBack={() => setView("list")}
          />
        )}
        {view === "itinerary" && itinerary && <Itinerary itinerary={itinerary} onBack={() => setView("list")} />}
      </div>
    </div>
  );
}

function TabStub({ emoji, title, note }) {
  return (
    <div className="flex flex-col items-center justify-center h-full px-10 text-center pt-24">
      <div className="w-24 h-24 rounded-full bg-white flex items-center justify-center text-5xl shadow-sm">{emoji}</div>
      <h1 className="mt-6 text-[28px] font-bold">{title}</h1>
      <p className="mt-2 text-ios-gray leading-relaxed">{note}</p>
    </div>
  );
}
