import { useState } from "react";
import { MapBackdrop, PhotoTile, spotEmoji } from "../lib/ui.jsx";

// iOS system palette for day pills
const PILL_COLORS = ["bg-[#007AFF]", "bg-[#FF9500]", "bg-[#34C759]", "bg-[#FF3B30]", "bg-[#AF52DE]", "bg-[#5AC8FA]", "bg-[#FF2D55]"];

export default function Itinerary({ itinerary, onBack }) {
  const [tab, setTab] = useState("Overview");
  const days = itinerary.days;
  const totalSpots = days.reduce((n, d) => n + d.spots.length, 0);
  const locations = [...new Set(days.map((d) => d.location))];
  const title = `${days.length}-Day ${locations.join(" & ")} Trip`;
  const tabs = ["Overview", "Unplanned", ...days.map((d) => `Day ${d.day}`)];
  const visible = tab === "Overview" ? days : days.filter((d) => `Day ${d.day}` === tab);

  return (
    <div className="absolute inset-0 z-30 flex flex-col bg-ios-bg">
      <MapBackdrop className="h-[34%] shrink-0">
        <button onClick={onBack} className="absolute top-5 left-4 w-10 h-10 rounded-full bg-white shadow flex items-center justify-center text-gray-600">
          ↩
        </button>
        <div className="absolute top-5 right-4 flex flex-col gap-3">
          <span className="w-10 h-10 rounded-full bg-white shadow flex items-center justify-center">✏️</span>
          <span className="w-10 h-10 rounded-full bg-white shadow flex items-center justify-center">📍</span>
        </div>
        {days.slice(0, 3).map((d, i) => (
          <span
            key={d.day}
            className={`absolute ${PILL_COLORS[i % PILL_COLORS.length]} text-white font-bold px-4 py-1.5 rounded-full text-sm shadow`}
            style={{ top: `${22 + i * 24}%`, left: `${18 + i * 22}%` }}
          >
            Day {d.day} • {d.total_distance_km}km
          </span>
        ))}
      </MapBackdrop>

      <div className="flex-1 -mt-7 rounded-t-[28px] bg-ios-bg overflow-y-auto no-scrollbar px-4 pt-3 pb-10">
        <div className="w-10 h-1.5 rounded-full bg-gray-300 mx-auto mb-4" />

        {/* header */}
        <div className="bg-white rounded-2xl p-4 flex gap-4 items-start shadow-[0_1px_4px_rgba(0,0,0,0.04)]">
          <PhotoTile name={locations[0] + " temple"} className="w-[72px] h-[88px] rounded-xl text-3xl" />
          <div className="flex-1">
            <h1 className="text-[22px] font-bold leading-tight">{title}</h1>
            <p className="text-ios-gray font-medium mt-1 text-[15px]">
              {days.length} days • {totalSpots} spots
            </p>
            <button className="mt-2 px-4 py-1.5 rounded-full bg-ios-bluebg text-ios-blue font-semibold text-sm">Choose dates</button>
          </div>
          <button className="w-10 h-10 rounded-xl bg-ios-bg flex items-center justify-center text-gray-500">⬆️</button>
        </div>

        {/* tabs */}
        <div className="flex gap-2 overflow-x-auto no-scrollbar mt-4 pb-1">
          {tabs.map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`shrink-0 px-5 py-2 rounded-full font-semibold text-[15px] ${
                tab === t ? "bg-ios-blue text-white" : "bg-white text-gray-600"
              }`}
            >
              {t === "Overview" ? "🗺️ Overview" : t}
            </button>
          ))}
        </div>

        {/* add lodging */}
        <div className="mt-4 flex items-center gap-4 rounded-2xl border-2 border-dashed border-gray-300 px-4 py-3.5">
          <span className="w-9 h-9 rounded-lg bg-white flex items-center justify-center text-xl text-gray-500">+</span>
          <div>
            <div className="font-bold text-[16px]">Add hotel or lodging</div>
            <div className="text-ios-gray font-medium text-[14px]">Hotel, Airbnb, Hostel...</div>
          </div>
        </div>

        {tab === "Unplanned" ? (
          <p className="text-center text-ios-gray font-medium py-10">Nothing unplanned — every spot is scheduled 🎉</p>
        ) : (
          <div className="mt-4 space-y-3">
            {visible.map((d) => (
              <DayCard key={d.day} day={d} color={PILL_COLORS[(d.day - 1) % PILL_COLORS.length]} expandedDefault={tab !== "Overview"} />
            ))}
          </div>
        )}

        {/* summary */}
        <div className="mt-5 bg-white rounded-2xl px-4 py-4 shadow-[0_1px_4px_rgba(0,0,0,0.04)]">
          <div className="font-bold text-[17px] mb-1">About this trip</div>
          <p className="text-gray-500 font-normal leading-relaxed text-[15px]">{itinerary.summary}</p>
        </div>
      </div>
    </div>
  );
}

function DayCard({ day, color, expandedDefault }) {
  const [open, setOpen] = useState(expandedDefault);
  return (
    <div className="bg-white rounded-2xl px-4 py-4 shadow-[0_1px_4px_rgba(0,0,0,0.04)]">
      <button onClick={() => setOpen(!open)} className="w-full flex items-center gap-3 text-left">
        <span className={`${color} text-white font-bold px-3.5 py-1 rounded-full text-[14px]`}>Day {day.day}</span>
        <span className="flex-1 font-bold text-[18px]">{day.location}</span>
        <span className="text-ios-gray font-medium text-[14px] whitespace-nowrap">
          {day.total_distance_km}km • {day.spots.length} spots
        </span>
      </button>

      <div className="flex gap-2.5 mt-3.5 overflow-x-auto no-scrollbar">
        {day.spots.map((s) => (
          <PhotoTile key={s.name} name={s.name} />
        ))}
      </div>

      {open && (
        <div className="mt-4 space-y-3">
          {day.spots.map((s, i) => (
            <div key={s.name} className="flex gap-3">
              <span className="w-9 h-9 shrink-0 rounded-full bg-ios-bg flex items-center justify-center text-lg">{spotEmoji(s.name)}</span>
              <div>
                <div className="font-bold text-[15px]">{i + 1}. {s.name}</div>
                <div className="text-gray-500 text-[14px]">{s.description}</div>
                {s.distance_from_previous_km > 0 && (
                  <div className="text-ios-gray font-medium text-[13px] mt-0.5">↔ {s.distance_from_previous_km} km from previous stop</div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
