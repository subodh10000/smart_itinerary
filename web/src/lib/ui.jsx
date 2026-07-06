// Shared iOS-style icons + offline placeholder art.

export const Check = ({ className = "w-5 h-5 text-ios-green" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={className}>
    <path d="M5 13l4 4L19 7" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const CheckCircle = ({ className = "w-6 h-6 text-ios-green" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={className}>
    <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="2" />
    <path d="M8 12.5l2.5 2.5L16 9.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const Spinner = ({ className = "w-5 h-5 text-ios-blue" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={`animate-spin ${className}`}>
    <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" className="opacity-20" />
    <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

export const Globe = ({ className = "w-7 h-7 text-ios-blue" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={className} stroke="currentColor" strokeWidth="1.6">
    <circle cx="12" cy="12" r="9" />
    <path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z" />
  </svg>
);

export const XIcon = ({ className = "w-5 h-5" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={className} stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
    <path d="M6 6l12 12M18 6L6 18" />
  </svg>
);

export const ChevronLeft = ({ className = "w-5 h-5" }) => (
  <svg viewBox="0 0 24 24" fill="none" className={className} stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M15 18l-6-6 6-6" />
  </svg>
);

export const Ellipsis = ({ className = "w-6 h-6 text-gray-400" }) => (
  <svg viewBox="0 0 24 24" fill="currentColor" className={className}>
    <circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" />
  </svg>
);

/* ---- Tab bar icons (stroke style, filled feel when active via color) ---- */
const T = ({ children, className }) => (
  <svg viewBox="0 0 28 28" fill="none" className={className} stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);
export const TabIcons = {
  Discover: (p) => (
    <T {...p}>
      <path d="M14 4l1.8 5.4L21 11l-5.2 1.6L14 18l-1.8-5.4L7 11l5.2-1.6L14 4z" fill="currentColor" stroke="none" />
      <path d="M21.5 17l.9 2.6 2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9.9-2.6z" fill="currentColor" stroke="none" />
    </T>
  ),
  Explore: (p) => (
    <T {...p}>
      <path d="M4 7l6-2.5 8 2.5 6-2.5V21l-6 2.5-8-2.5L4 23V7z" transform="scale(0.85) translate(1.5 -1)" />
      <path d="M10 4.5v16M18 7v16" transform="scale(0.85) translate(1.5 -1)" />
    </T>
  ),
  Assistant: (p) => (
    <T {...p}>
      <path d="M5 6.5h18a1.5 1.5 0 0 1 1.5 1.5v10a1.5 1.5 0 0 1-1.5 1.5H12l-4.5 4v-4H5A1.5 1.5 0 0 1 3.5 18V8A1.5 1.5 0 0 1 5 6.5z" transform="translate(-0.5 -1.5)" />
      <path d="M8.5 11.5h11M8.5 15h7" transform="translate(-0.5 -1.5)" />
    </T>
  ),
  Planner: (p) => (
    <T {...p}>
      <rect x="4" y="5.5" width="20" height="18" rx="3" />
      <path d="M4 10.5h20M9.5 3.5v4M18.5 3.5v4" />
      <circle cx="9.5" cy="15" r="1" fill="currentColor" stroke="none" />
      <circle cx="14" cy="15" r="1" fill="currentColor" stroke="none" />
      <circle cx="18.5" cy="15" r="1" fill="currentColor" stroke="none" />
      <circle cx="9.5" cy="19" r="1" fill="currentColor" stroke="none" />
      <circle cx="14" cy="19" r="1" fill="currentColor" stroke="none" />
    </T>
  ),
  Profile: (p) => (
    <T {...p}>
      <circle cx="14" cy="14" r="11" />
      <circle cx="14" cy="11.5" r="3.5" />
      <path d="M7 22.5c1.6-3 4-4.5 7-4.5s5.4 1.5 7 4.5" />
    </T>
  ),
};

/* ---- Offline placeholder photo tiles ---- */
const PALETTES = [
  "from-amber-200 via-orange-300 to-rose-300",
  "from-sky-200 via-cyan-300 to-teal-300",
  "from-emerald-200 via-green-300 to-lime-300",
  "from-violet-200 via-purple-300 to-fuchsia-300",
  "from-rose-200 via-pink-300 to-red-300",
  "from-indigo-200 via-blue-300 to-sky-300",
];
const EMOJI_RULES = [
  [/temple|stupa|pashupatinath|swayambhu|boudha|pagoda|monkey|durbar|palace|square|monastery|gumba/i, "🛕"],
  [/lake|falls|river|canoe|boat|tal/i, "🌊"],
  [/safari|rhino|jungle|wildlife|elephant|park|reserve/i, "🦏"],
  [/sunrise|viewpoint|sarangkot|mountain|peace|himalaya|trek|everest|annapurna|hill|danda/i, "🏔️"],
  [/food|momo|market|bazaar|thamel|eating|asan|restaurant/i, "🍜"],
  [/village|cycle|bicycle|tharu|culture|museum/i, "🚲"],
  [/cave|gufa/i, "🕳️"],
];
const hash = (s) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 997, 7);

export function spotEmoji(name) {
  for (const [re, e] of EMOJI_RULES) if (re.test(name)) return e;
  return "📍";
}

export function PhotoTile({ name, className = "w-16 h-16 rounded-xl" }) {
  return (
    <div
      title={name}
      className={`shrink-0 bg-gradient-to-br ${PALETTES[hash(name) % PALETTES.length]} flex items-center justify-center text-2xl ${className}`}
    >
      {spotEmoji(name)}
    </div>
  );
}

// Soft fake-map backdrop (green landmass, water, faint roads).
export function MapBackdrop({ children, className = "" }) {
  return (
    <div className={`relative overflow-hidden bg-[#eef3ea] ${className}`}>
      <svg className="absolute inset-0 w-full h-full" viewBox="0 0 400 400" preserveAspectRatio="xMidYMid slice">
        <rect width="400" height="400" fill="#eef3ea" />
        <path d="M-40 260 Q 120 180 200 300 T 460 320 L 460 460 L -40 460 Z" fill="#cfe3f5" />
        <path d="M60 -40 Q 180 90 90 220 Q 40 300 -60 260 Z" fill="#dcead2" />
        <path d="M300 -60 Q 380 60 320 160 Q 280 230 400 260 L 460 240 L 460 -60 Z" fill="#dcead2" />
        <path d="M-20 120 Q 150 140 250 60" stroke="#c9d4e0" strokeWidth="5" fill="none" />
        <path d="M120 420 Q 170 260 320 220 Q 400 200 430 120" stroke="#c9d4e0" strokeWidth="5" fill="none" />
        <path d="M-20 200 Q 120 210 180 300" stroke="#d8e0e9" strokeWidth="3" fill="none" />
        {["Thamel", "Lakeside", "Sauraha", "Nagarkot", "Patan"].map((t, i) => (
          <text key={t} x={60 + i * 70} y={80 + (i % 3) * 90} fontSize="13" fill="#8a97a8" fontFamily="-apple-system, sans-serif">
            {t}
          </text>
        ))}
      </svg>
      {children}
    </div>
  );
}
