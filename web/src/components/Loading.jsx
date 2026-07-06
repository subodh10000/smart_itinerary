import { useEffect, useRef } from "react";
import { Check, CheckCircle, Globe, MapBackdrop, Spinner } from "../lib/ui.jsx";

const MILESTONES = ["Cross-referencing sources", "Building recommendations", "Validating itinerary"];

const StepCard = ({ icon, title, children }) => (
  <div className="rounded-2xl bg-white shadow-[0_1px_4px_rgba(0,0,0,0.05)] px-4 py-4 flex gap-3">
    <div className="flex-1">
      <div className="flex items-center gap-2.5">
        <CheckCircle className="w-6 h-6 text-ios-green shrink-0" />
        <span className="font-bold text-[17px] leading-snug">{title}</span>
      </div>
      <div className="mt-2 ml-9 space-y-1.5">{children}</div>
    </div>
    <div className="shrink-0 pt-1">{icon}</div>
  </div>
);

const Sub = ({ done, label }) => (
  <div className="flex items-center gap-2.5">
    {done ? <Check className="w-5 h-5 text-ios-green shrink-0" /> : <Spinner className="w-4 h-4 text-ios-blue shrink-0" />}
    <span className={`font-medium text-[15px] ${done ? "text-gray-500" : "text-ios-blue"}`}>{label}</span>
  </div>
);

export default function Loading({ statuses, done, error, onRetry, onBack }) {
  const endRef = useRef(null);
  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), [statuses.length, done, error]);

  const searches = statuses.filter((s) => s.startsWith("Searching"));
  const reads = statuses.filter((s) => s.startsWith("Reading "));
  const milestones = MILESTONES.filter((m) => statuses.includes(m));

  return (
    <div className="absolute inset-0 z-30 flex flex-col bg-ios-bg">
      <MapBackdrop className="h-[38%] shrink-0">
        <button onClick={onBack} className="absolute top-5 left-4 w-10 h-10 rounded-full bg-white shadow flex items-center justify-center text-gray-600">
          ↩
        </button>
      </MapBackdrop>

      <div className="flex-1 -mt-6 rounded-t-[28px] bg-ios-bg overflow-y-auto no-scrollbar px-4 pt-5 pb-8 space-y-3">
        <StepCard title="Starting to plan your trip" icon={<span className="text-2xl">✨</span>}>
          <Sub done label="Getting started" />
          {searches.map((s) => (
            <Sub key={s} done label={s} />
          ))}
        </StepCard>

        {reads.map((r) => (
          <StepCard key={r} title={r.replace(/^Reading /, "")} icon={<Globe />}>
            <Sub done label="Reading page" />
          </StepCard>
        ))}

        {milestones.length > 0 && (
          <StepCard title="Building your itinerary" icon={<span className="text-2xl">🗺️</span>}>
            <Sub done label="Getting started" />
            {milestones.map((m, i) => (
              <Sub key={m} done={done || i < milestones.length - 1} label={m} />
            ))}
          </StepCard>
        )}

        {done && (
          <StepCard title="Finished planning your trip!" icon={<span className="text-2xl">🎉</span>}>
            <Sub done label="Opening your itinerary" />
          </StepCard>
        )}

        {error && (
          <div className="rounded-2xl bg-white border border-red-200 px-4 py-4">
            <p className="font-bold text-ios-red mb-3">{error}</p>
            <div className="flex gap-3">
              <button onClick={onRetry} className="px-5 py-2.5 rounded-full bg-gradient-to-r from-[#F03A2F] to-[#FF9500] text-white font-bold">
                Retry
              </button>
              <button onClick={onBack} className="px-5 py-2.5 rounded-full bg-ios-bg font-bold text-gray-600">
                Back
              </button>
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>
    </div>
  );
}
