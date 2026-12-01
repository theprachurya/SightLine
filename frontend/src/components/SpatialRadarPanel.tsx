import { useState } from "react";
import type { AnalysisState, TrackInfo } from "../types";
import { levelHex, levelText } from "../utils/risk";

export default function SpatialRadarPanel({ s }: { s: AnalysisState | null }) {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const tracks = s?.tracks ?? [];
  const bs = s?.blind_spots ?? { left: { level: "clear", ids: [] }, right: { level: "clear", ids: [] } };
  const selectedTrack: TrackInfo | undefined =
    tracks.find((t) => t.id === selectedId) ?? tracks.slice().sort((a, b) => b.risk_score - a.risk_score)[0];

  const leftConeColor = bs.left.level === "high" ? "rgba(239,68,68,0.28)" : bs.left.level !== "clear" ? "rgba(245,158,11,0.20)" : "rgba(59,130,246,0.06)";
  const rightConeColor = bs.right.level === "high" ? "rgba(239,68,68,0.28)" : bs.right.level !== "clear" ? "rgba(245,158,11,0.20)" : "rgba(59,130,246,0.06)";

  return (
    <section className="rounded-lg border border-line bg-panel p-4">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold">Spatial ADAS Bird&apos;s-Eye Radar</h2>
          <p className="text-xs text-slate-400">
            Projected top-down proximity &amp; lateral lane telemetry (relative scale — simulation only).
          </p>
        </div>
        <span className="rounded border border-line px-2 py-0.5 text-xs tabular-nums text-slate-300">
          {tracks.length} active track{tracks.length === 1 ? "" : "s"}
        </span>
      </div>

      <div className="grid gap-4 md:grid-cols-[1.5fr_1fr]">
        <div className="overflow-hidden rounded-md border border-line bg-bg/80 p-2">
          <svg viewBox="0 0 360 220" className="h-56 w-full select-none" role="img" aria-label="2D Bird's-Eye Spatial Radar">
            {/* Background lane corridor */}
            <rect x="0" y="0" width="360" height="220" fill="#0b1220" />
            <line x1="125" y1="0" x2="125" y2="220" stroke="#1f2937" strokeDasharray="6 6" strokeWidth="1.5" />
            <line x1="235" y1="0" x2="235" y2="220" stroke="#1f2937" strokeDasharray="6 6" strokeWidth="1.5" />

            {/* Proximity range arcs */}
            <circle cx="180" cy="196" r="158" fill="none" stroke="#1e293b" strokeWidth="1" />
            <circle cx="180" cy="196" r="108" fill="none" stroke="#1e293b" strokeWidth="1" />
            <circle cx="180" cy="196" r="60" fill="none" stroke="#334155" strokeWidth="1" />
            <text x="184" y="46" fill="#475569" fontSize="9">FAR</text>
            <text x="184" y="96" fill="#475569" fontSize="9">MEDIUM</text>
            <text x="184" y="144" fill="#64748b" fontSize="9">NEAR</text>

            {/* Left & Right Blind-Spot Cones */}
            <polygon points="164,194 0,48 0,215" fill={leftConeColor} stroke={bs.left.level !== "clear" ? "#f59e0b" : "#1e293b"} strokeWidth="1" />
            <polygon points="196,194 360,48 360,215" fill={rightConeColor} stroke={bs.right.level !== "clear" ? "#f59e0b" : "#1e293b"} strokeWidth="1" />

            {/* Ego Vehicle Marker */}
            <rect x="166" y="180" width="28" height="32" rx="6" fill="#2563eb" stroke="#93c5fd" strokeWidth="1.5" />
            <text x="180" y="199" textAnchor="middle" fill="#ffffff" fontSize="8" fontWeight="bold">EGO</text>

            {/* Live Tracked Targets */}
            {tracks.map((t) => {
              const cxFrac = Math.max(0.05, Math.min(0.95, t.cx_frac ?? 0.5));
              const prox = Math.max(0.02, Math.min(0.98, t.proximity));
              const rx = 28 + cxFrac * 304;
              const ry = 28 + (1 - prox) * 142;
              const fill = levelHex[t.risk_level];
              const isSelected = selectedTrack?.id === t.id;
              return (
                <g
                  key={t.id}
                  className="cursor-pointer"
                  onClick={() => setSelectedId(t.id)}
                >
                  {t.risk_level === "high" && (
                    <circle cx={rx} cy={ry} r="15" fill={fill} opacity="0.24" />
                  )}
                  <circle
                    cx={rx}
                    cy={ry}
                    r={isSelected ? 10 : 8}
                    fill={fill}
                    stroke={isSelected ? "#ffffff" : "#0f172a"}
                    strokeWidth={isSelected ? 2 : 1.5}
                  />
                  {t.motion === "approaching" && (
                    <line x1={rx} y1={ry + 9} x2={rx} y2={ry + 20} stroke={fill} strokeWidth="2" />
                  )}
                  <text x={rx} y={ry - 12} textAnchor="middle" fill="#e2e8f0" fontSize="9" fontWeight="600">
                    #{t.id} {t.label.slice(0, 5)}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        <div className="flex flex-col justify-between rounded-md border border-line bg-bg/50 p-3 text-sm">
          {selectedTrack ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <span className="font-semibold capitalize">
                  {selectedTrack.label} #{selectedTrack.id}
                </span>
                <span className={`font-semibold uppercase ${levelText[selectedTrack.risk_level]}`}>
                  {selectedTrack.risk_score} · {selectedTrack.risk_level}
                </span>
              </div>
              <dl className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <dt className="text-slate-400">Relative nearness</dt>
                  <dd className="tabular-nums">{Math.round(selectedTrack.proximity * 100)}% ({selectedTrack.depth_label})</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Motion vector</dt>
                  <dd className="capitalize">{selectedTrack.motion} ({selectedTrack.speed} px/s)</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Est. Time-to-Collision</dt>
                  <dd className="tabular-nums">{selectedTrack.ttc !== null ? `${selectedTrack.ttc} s` : "None"}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Lateral frame pos</dt>
                  <dd className="tabular-nums">{Math.round((selectedTrack.cx_frac ?? 0.5) * 100)}%</dd>
                </div>
              </dl>
              {selectedTrack.reasons.length > 0 && (
                <p className="rounded border border-line bg-panel px-2 py-1 text-xs text-slate-300">
                  {selectedTrack.reasons.join(" · ")}
                </p>
              )}
            </div>
          ) : (
            <div className="flex h-full items-center justify-center text-center text-xs text-slate-400">
              Start a camera, upload a clip, or launch a synthetic ADAS scenario to populate live spatial radar vectors.
            </div>
          )}
          <div className="mt-2 flex items-center justify-between border-t border-line pt-2 text-[11px] text-slate-500">
            <span>Left zone: {bs.left.level}</span>
            <span>Right zone: {bs.right.level}</span>
          </div>
        </div>
      </div>
    </section>
  );
}
