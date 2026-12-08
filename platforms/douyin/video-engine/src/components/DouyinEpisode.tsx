import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { BeatData, EpisodeData, ManifestData } from "../types";

const FONT_STACK =
  '"PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, BlinkMacSystemFont, sans-serif';
const MONO_STACK = '"Menlo", "SF Mono", "PingFang SC", monospace';

const ACCENTS = {
  cyan: {
    main: "#22D3EE",
    soft: "rgba(34,211,238,0.14)",
    border: "rgba(34,211,238,0.45)",
    glow: "rgba(34,211,238,0.24)",
  },
  amber: {
    main: "#FBBF24",
    soft: "rgba(251,191,36,0.14)",
    border: "rgba(251,191,36,0.45)",
    glow: "rgba(251,191,36,0.24)",
  },
  violet: {
    main: "#A78BFA",
    soft: "rgba(167,139,250,0.14)",
    border: "rgba(167,139,250,0.45)",
    glow: "rgba(167,139,250,0.24)",
  },
  crimson: {
    main: "#DC2626",
    soft: "rgba(220,38,38,0.11)",
    border: "rgba(220,38,38,0.75)",
    glow: "rgba(220,38,38,0.22)",
  },
};

function animateNumericText(raw: string, progress: number): string {
  const m = raw.match(/^(.*?)(\d+(?:\.\d+)?)(.*)$/);
  if (!m) return raw;
  const [, prefix, numStr, suffix] = m;
  const target = parseFloat(numStr);
  const current = target * Math.min(1, Math.max(0, progress));
  const formatted = numStr.includes(".")
    ? current.toFixed(numStr.split(".")[1].length)
    : String(Math.round(current));
  return `${prefix}${formatted}${suffix}`;
}

const BeatStage: React.FC<{
  beat: BeatData;
  accent: (typeof ACCENTS)["cyan"];
  localFrame: number;
  fps: number;
  beatFrames: number;
  isEditorial?: boolean;
}> = ({ beat, accent, localFrame, fps, beatFrames, isEditorial = false }) => {
  if (beat.layout === "news_quotes") {
    const quotes = beat.quotes || [];
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
        {quotes.map((q, idx) => {
          const s = spring({
            frame: Math.max(0, localFrame - idx * 8 - 2),
            fps,
            config: { damping: 15, stiffness: 165 },
          });
          const ty = interpolate(s, [0, 1], [42, 0]);
          return (
            <div
              key={idx}
              style={{
                transform: `translateY(${ty}px) scale(${interpolate(s, [0, 1], [0.95, 1])})`,
                opacity: s,
                background: isEditorial ? "#FFFFFF" : "rgba(15,23,42,0.88)",
                border: isEditorial ? "3px solid #111827" : `1.5px solid ${accent.border}`,
                borderLeft: `10px solid ${accent.main}`,
                borderRadius: 24,
                padding: "28px 32px",
                boxShadow: isEditorial ? "8px 8px 0px rgba(17,24,39,0.14)" : "0 18px 40px rgba(2,6,23,0.55)",
                display: "flex",
                flexDirection: "column",
                gap: 12,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <div
                  style={{
                    fontSize: 25,
                    fontWeight: 900,
                    color: isEditorial ? "#DC2626" : accent.main,
                  }}
                >
                  {q.source}
                </div>
                {q.tag ? (
                  <div
                    style={{
                      fontSize: 22,
                      fontWeight: 800,
                      padding: "6px 14px",
                      borderRadius: 999,
                      background: isEditorial ? "#FEF2F2" : accent.soft,
                      color: isEditorial ? "#B91C1C" : accent.main,
                      border: `1.5px solid ${isEditorial ? "#FECACA" : accent.border}`,
                    }}
                  >
                    {q.tag}
                  </div>
                ) : null}
              </div>
              <div
                style={{
                  fontSize: 34,
                  fontWeight: 800,
                  color: isEditorial ? "#111827" : "#F8FAFC",
                  lineHeight: 1.38,
                }}
              >
                {q.quote}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  if (beat.layout === "hero_terminal") {
    const lines = beat.terminal_lines || [];
    const boxSpring = spring({ frame: localFrame, fps, config: { damping: 16, stiffness: 155 } });
    const boxY = interpolate(boxSpring, [0, 1], [60, 0]);
    const totalChars = lines.reduce((acc, ln) => acc + ln.length + 4, 0);
    const typingWindow = Math.max(36, Math.floor(beatFrames * 0.62));
    const charsPerFrame = Math.max(1.85, totalChars / typingWindow);
    let charBudget = Math.max(0, Math.floor((localFrame - 4) * charsPerFrame));
    const cursorOn = Math.floor(localFrame / 9) % 2 === 0;

    return (
      <div
        style={{
          transform: `translateY(${boxY}px) scale(${interpolate(boxSpring, [0, 1], [0.96, 1])})`,
          opacity: boxSpring,
          background: "rgba(9,13,24,0.95)",
          border: `1.5px solid ${accent.border}`,
          borderRadius: 24,
          overflow: "hidden",
          boxShadow: "0 24px 54px rgba(2,6,23,0.78)",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "20px 26px",
            background: "rgba(30,41,59,0.68)",
            borderBottom: "1px solid rgba(148,163,184,0.16)",
          }}
        >
          <div style={{ width: 15, height: 15, borderRadius: "50%", background: "#EF4444" }} />
          <div style={{ width: 15, height: 15, borderRadius: "50%", background: "#F59E0B" }} />
          <div style={{ width: 15, height: 15, borderRadius: "50%", background: "#10B981" }} />
          <div style={{ marginLeft: 10, fontSize: 23, color: "#94A3B8", fontFamily: MONO_STACK }}>
            {beat.terminal_title || "lucas-ai — zsh"}
          </div>
        </div>
        <div
          style={{
            padding: "32px 30px",
            display: "flex",
            flexDirection: "column",
            gap: 18,
            fontFamily: MONO_STACK,
            fontSize: 26,
            lineHeight: 1.45,
            minHeight: 360,
          }}
        >
          {lines.map((ln, idx) => {
            if (charBudget <= 0) return null;
            const shown = ln.slice(0, charBudget);
            const isTypingHere = charBudget < ln.length;
            charBudget -= ln.length + 5;
            const color = ln.startsWith("$")
              ? "#38BDF8"
              : ln.startsWith("✓")
                ? "#34D399"
                : "#FBBF24";
            return (
              <div key={idx} style={{ color, fontWeight: 700 }}>
                {shown}
                {isTypingHere && cursorOn ? "▍" : ""}
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  if (beat.layout === "cards") {
    const cards = beat.cards || [];
    return (
      <>
        {cards.map((c, idx) => {
          const s = spring({
            frame: Math.max(0, localFrame - idx * 8 - 4),
            fps,
            config: { damping: 15, stiffness: 150 },
          });
          const ty = interpolate(s, [0, 1], [55, 0]);
          return (
            <div
              key={idx}
              style={{
                transform: `translateY(${ty}px) scale(${interpolate(s, [0, 1], [0.96, 1])})`,
                opacity: s,
                background: isEditorial ? "#FFFFFF" : "rgba(15,23,42,0.82)",
                border: isEditorial ? "2.5px solid #111827" : "1.5px solid rgba(148,163,184,0.22)",
                borderLeft: `8px solid ${accent.main}`,
                borderRadius: 24,
                padding: "30px 34px",
                boxShadow: isEditorial ? "7px 7px 0px rgba(17,24,39,0.12)" : "0 18px 42px rgba(2,6,23,0.55)",
              }}
            >
              <div
                style={{
                  display: "inline-block",
                  fontSize: 24,
                  fontWeight: 800,
                  color: accent.main,
                  background: accent.soft,
                  padding: "6px 16px",
                  borderRadius: 10,
                  marginBottom: 14,
                }}
              >
                {c.badge}
              </div>
              <div
                style={{
                  fontSize: 38,
                  fontWeight: 900,
                  color: isEditorial ? "#111827" : "#F8FAFC",
                  lineHeight: 1.25,
                  marginBottom: 10,
                }}
              >
                {c.title}
              </div>
              <div style={{ fontSize: 28, fontWeight: 600, color: isEditorial ? "#374151" : "#CBD5E1", lineHeight: 1.42 }}>
                {c.desc}
              </div>
            </div>
          );
        })}
      </>
    );
  }

  if (beat.layout === "grid2x2") {
    const items = beat.items || [];
    return (
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 22 }}>
        {items.map((it, idx) => {
          const s = spring({
            frame: Math.max(0, localFrame - idx * 6 - 4),
            fps,
            config: { damping: 14, stiffness: 170 },
          });
          return (
            <div
              key={idx}
              style={{
                transform: `scale(${interpolate(s, [0, 1], [0.85, 1])}) translateY(${interpolate(s, [0, 1], [30, 0])}px)`,
                opacity: s,
                background: isEditorial ? "#FFFFFF" : "rgba(15,23,42,0.84)",
                border: isEditorial ? "2.5px solid #111827" : `1.5px solid ${accent.border}`,
                borderRadius: 24,
                padding: "32px 26px",
                boxShadow: isEditorial ? "6px 6px 0px rgba(17,24,39,0.12)" : "none",
                display: "flex",
                flexDirection: "column",
                gap: 12,
              }}
            >
              <div
                style={{
                  fontSize: 32,
                  fontWeight: 800,
                  color: accent.main,
                  fontFamily: MONO_STACK,
                }}
              >
                {it.icon}
              </div>
              <div style={{ fontSize: 34, fontWeight: 900, color: isEditorial ? "#111827" : "#FFFFFF", lineHeight: 1.2 }}>
                {it.title}
              </div>
              <div style={{ fontSize: 25, fontWeight: 600, color: isEditorial ? "#374151" : "#CBD5E1", lineHeight: 1.4 }}>{it.desc}</div>
            </div>
          );
        })}
      </div>
    );
  }

  if (beat.layout === "metrics") {
    const metrics = beat.metrics || [];
    return (
      <>
        {metrics.map((m, idx) => {
          const s = spring({
            frame: Math.max(0, localFrame - idx * 8 - 4),
            fps,
            config: { damping: 16, stiffness: 140 },
          });
          const numProg = interpolate(localFrame - idx * 8 - 6, [0, 22], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const displayVal = animateNumericText(m.value, numProg);
          return (
            <div
              key={idx}
              style={{
                transform: `translateX(${interpolate(s, [0, 1], [-45, 0])}px)`,
                opacity: s,
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                background: isEditorial ? "#FFFFFF" : "rgba(15,23,42,0.85)",
                border: isEditorial ? "2.5px solid #111827" : `1.5px solid ${accent.border}`,
                borderRadius: 24,
                padding: "34px 36px",
                boxShadow: isEditorial ? "6px 6px 0px rgba(17,24,39,0.12)" : "none",
              }}
            >
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ fontSize: 34, fontWeight: 900, color: isEditorial ? "#111827" : "#F8FAFC" }}>{m.label}</div>
                <div style={{ fontSize: 25, fontWeight: 600, color: isEditorial ? "#4B5563" : "#94A3B8" }}>{m.sub}</div>
              </div>
              <div
                style={{
                  fontSize: 56,
                  fontWeight: 900,
                  color: accent.main,
                  letterSpacing: -1,
                }}
              >
                {displayVal}
              </div>
            </div>
          );
        })}
      </>
    );
  }

  if (beat.layout === "comparison" && beat.left && beat.right) {
    const sLeft = spring({ frame: Math.max(0, localFrame - 4), fps, config: { damping: 15, stiffness: 140 } });
    const sRight = spring({ frame: Math.max(0, localFrame - 12), fps, config: { damping: 15, stiffness: 140 } });
    return (
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 22 }}>
        {[
          { col: beat.left, s: sLeft, fromX: -50, hl: true },
          { col: beat.right, s: sRight, fromX: 50, hl: false },
        ].map(({ col, s, fromX, hl }, idx) => (
          <div
            key={idx}
            style={{
              transform: `translateX(${interpolate(s, [0, 1], [fromX, 0])}px)`,
              opacity: s,
              background: isEditorial
                ? hl
                  ? "#FEF2F2"
                  : "#FFFFFF"
                : hl
                  ? "rgba(17,26,48,0.94)"
                  : "rgba(15,23,42,0.85)",
              border: isEditorial
                ? `3px solid ${hl ? accent.main : "#111827"}`
                : `1.5px solid ${hl ? accent.border : "rgba(148,163,184,0.26)"}`,
              borderRadius: 24,
              padding: "34px 28px",
              display: "flex",
              flexDirection: "column",
              gap: 18,
              boxShadow: isEditorial
                ? hl
                  ? `6px 6px 0px ${accent.main}`
                  : "6px 6px 0px rgba(17,24,39,0.14)"
                : hl
                  ? `0 0 32px ${accent.glow}`
                  : "none",
            }}
          >
            {col.badge ? (
              <div
                style={{
                  alignSelf: "flex-start",
                  fontSize: 22,
                  fontWeight: 800,
                  color: isEditorial ? (hl ? "#FFFFFF" : "#111827") : hl ? accent.main : "#94A3B8",
                  background: isEditorial ? (hl ? accent.main : "#E5E7EB") : hl ? accent.soft : "rgba(148,163,184,0.14)",
                  padding: "6px 14px",
                  borderRadius: 10,
                }}
              >
                {col.badge}
              </div>
            ) : null}
            <div style={{ fontSize: 28, fontWeight: 800, color: isEditorial ? "#374151" : "#94A3B8" }}>{col.title}</div>
            <div
              style={{
                fontSize: 44,
                fontWeight: 900,
                color: hl ? accent.main : isEditorial ? "#111827" : "#E2E8F0",
                lineHeight: 1.15,
              }}
            >
              {col.highlight}
            </div>
            <div style={{ fontSize: 24, color: isEditorial ? "#4B5563" : "#E2E8F0", fontWeight: 700 }}>{col.unit}</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 8 }}>
              {col.points.map((pt, pIdx) => (
                <div key={pIdx} style={{ fontSize: 25, fontWeight: 600, color: isEditorial ? "#1F2937" : "#CBD5E1", lineHeight: 1.35 }}>
                  • {pt}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (beat.layout === "hero_cta") {
    const s = spring({ frame: Math.max(0, localFrame - 4), fps, config: { damping: 14, stiffness: 150 } });
    const pulse = 1 + Math.sin(localFrame * 0.2) * 0.015;
    return (
      <div
        style={{
          transform: `scale(${interpolate(s, [0, 1], [0.9, 1]) * pulse})`,
          opacity: s,
          background: isEditorial
            ? "#FFFFFF"
            : "linear-gradient(145deg, rgba(15,23,42,0.95), rgba(30,41,59,0.86))",
          border: isEditorial ? "3px solid #111827" : `2.5px solid ${accent.border}`,
          borderRadius: 28,
          padding: "40px 36px",
          display: "flex",
          flexDirection: "column",
          gap: 24,
          boxShadow: isEditorial ? "10px 10px 0px #DC2626" : `0 0 46px ${accent.glow}`,
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            padding: "8px 20px",
            borderRadius: 999,
            background: isEditorial ? "#DC2626" : "linear-gradient(90deg, #22D3EE, #FBBF24)",
            color: isEditorial ? "#FFFFFF" : "#060913",
            fontSize: 24,
            fontWeight: 900,
          }}
        >
          {beat.cta_badge || "📌 建议先收藏备用 · 评论区一起交流"}
        </div>
        <div style={{ fontSize: 42, fontWeight: 900, color: isEditorial ? "#111827" : "#FFFFFF", lineHeight: 1.25 }}>
          {beat.cta_title}
        </div>
        {(beat.cta_points || []).map((pt, idx) => {
          const ps = spring({
            frame: Math.max(0, localFrame - 12 - idx * 8),
            fps,
            config: { damping: 14, stiffness: 160 },
          });
          return (
            <div
              key={idx}
              style={{
                transform: `translateY(${interpolate(ps, [0, 1], [24, 0])}px)`,
                opacity: ps,
                fontSize: 30,
                fontWeight: 800,
                color: isEditorial ? (idx === 0 ? "#1E3A8A" : "#991B1B") : "#E2E8F0",
                padding: "20px 24px",
                borderRadius: 16,
                background: isEditorial ? (idx === 0 ? "#EFF6FF" : "#FEF2F2") : accent.soft,
                border: isEditorial
                  ? `2px solid ${idx === 0 ? "#3B82F6" : "#EF4444"}`
                  : `1px solid ${accent.border}`,
              }}
            >
              {pt}
            </div>
          );
        })}
      </div>
    );
  }

  return null;
};

const BeatScene: React.FC<{
  beat: BeatData;
  beatIndex: number;
  totalBeats: number;
  globalFrame: number;
  totalFrames: number;
  beatFrames: number;
  isEditorial?: boolean;
}> = ({ beat, beatIndex, totalBeats, globalFrame, totalFrames, beatFrames, isEditorial = false }) => {
  const localFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = ACCENTS[beat.accent || (isEditorial ? "crimson" : "cyan")];
  const isHookBeat = beatIndex === 0;

  const headSpring = spring({
    frame: localFrame,
    fps,
    config: isHookBeat ? { damping: 12, stiffness: 210 } : { damping: 16, stiffness: 160 },
  });
  const subSpring = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: { damping: 16, stiffness: 180 },
  });
  const bannerSpring = spring({
    frame: Math.max(0, localFrame - Math.min(18, Math.floor(beatFrames * 0.28))),
    fps,
    config: { damping: 14, stiffness: 160 },
  });

  const driftX = Math.sin(globalFrame * 0.025) * 35;
  const driftY = Math.cos(globalFrame * 0.02) * 28;
  const gridOffset = (globalFrame * 0.6) % 54;
  const overallPct = Math.min(100, (globalFrame / Math.max(1, totalFrames)) * 100);

  return (
    <AbsoluteFill
      style={{
        width: 1080,
        height: 1920,
        background: isEditorial
          ? `radial-gradient(900px 660px at ${20 + driftX * 0.15}% ${18 + driftY * 0.15}%, rgba(220,38,38,0.08), transparent 65%), #FAF6EE`
          : `radial-gradient(900px 700px at ${20 + driftX * 0.15}% ${18 + driftY * 0.15}%, ${accent.glow}, transparent 65%), radial-gradient(800px 650px at 82% 72%, rgba(56,189,248,0.12), transparent 65%), linear-gradient(165deg, #060913 0%, #0B1224 55%, #070B16 100%)`,
        fontFamily: FONT_STACK,
        color: isEditorial ? "#111827" : "#F8FAFC",
        overflow: "hidden",
      }}
    >
      {/* Subtle moving background texture */}
      <div
        style={{
          position: "absolute",
          inset: -54,
          transform: `translateY(${gridOffset}px)`,
          backgroundImage: isEditorial
            ? "linear-gradient(rgba(17,24,39,0.04) 1px, transparent 1px)"
            : "linear-gradient(rgba(148,163,184,0.055) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.055) 1px, transparent 1px)",
          backgroundSize: isEditorial ? "100% 48px" : "54px 54px",
        }}
      />

      {/* Douyin safe zone: top 190px, right 165px, bottom 400px, left 64px */}
      <div
        style={{
          position: "absolute",
          top: 190,
          left: 64,
          right: 165,
          bottom: 400,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 22,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "10px 22px",
              borderRadius: 999,
              background: accent.soft,
              border: `1.5px solid ${accent.border}`,
              color: accent.main,
              fontSize: 26,
              fontWeight: 700,
            }}
          >
            <span
              style={{
                width: 12,
                height: 12,
                borderRadius: "50%",
                background: accent.main,
                boxShadow: `0 0 14px ${accent.main}`,
              }}
            />
            {beat.section}
          </div>
          <div
            style={{
              fontSize: 22,
              fontWeight: 700,
              color: isEditorial ? "#4B5563" : "rgba(226,232,240,0.72)",
              padding: "8px 16px",
              borderRadius: 10,
              background: isEditorial ? "rgba(17,24,39,0.07)" : "rgba(15,23,42,0.78)",
              border: isEditorial ? "1px solid rgba(17,24,39,0.18)" : "1px solid rgba(148,163,184,0.22)",
            }}
          >
            AI 辅助生成 · {beatIndex + 1}/{totalBeats}
          </div>
        </div>

        {/* Continuous global progress bar */}
        <div
          style={{
            width: "100%",
            height: 8,
            background: isEditorial ? "rgba(17,24,39,0.12)" : "rgba(148,163,184,0.16)",
            borderRadius: 999,
            overflow: "hidden",
            marginBottom: 42,
          }}
        >
          <div
            style={{
              width: `${overallPct}%`,
              height: "100%",
              borderRadius: 999,
              background: isEditorial ? "#DC2626" : `linear-gradient(90deg, ${accent.main}, #60A5FA)`,
            }}
          />
        </div>

        {/* Animated headline */}
        {beat.hook_tag ? (
          <div
            style={{
              alignSelf: "flex-start",
              marginBottom: 14,
              padding: "8px 20px",
              borderRadius: 12,
              background: isEditorial
                ? "#DC2626"
                : isHookBeat
                  ? "linear-gradient(90deg, rgba(239,68,68,0.28), rgba(251,191,36,0.28))"
                  : accent.soft,
              border: isEditorial
                ? "none"
                : isHookBeat
                  ? "1.5px solid rgba(251,191,36,0.8)"
                  : `1.5px solid ${accent.border}`,
              color: isEditorial ? "#FFFFFF" : isHookBeat ? "#FDE68A" : accent.main,
              fontSize: 26,
              fontWeight: 900,
              transform: `scale(${interpolate(headSpring, [0, 1], [0.88, 1])})`,
              opacity: headSpring,
            }}
          >
            {beat.hook_tag}
          </div>
        ) : null}

        <div
          style={{
            transform: `translateY(${interpolate(headSpring, [0, 1], [32, 0])}px) scale(${isHookBeat ? interpolate(headSpring, [0, 1], [1.06, 1]) : 1})`,
            opacity: headSpring,
            fontSize: 60,
            fontWeight: 900,
            lineHeight: 1.18,
            letterSpacing: -0.5,
            color: isEditorial ? "#0F172A" : "#FFFFFF",
            marginBottom: 34,
            textShadow: isEditorial ? "none" : "0 8px 28px rgba(0,0,0,0.45)",
          }}
        >
          {beat.headline}
        </div>

        {/* Dynamic motion stage */}
        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 24,
            paddingBottom: 150,
          }}
        >
          <BeatStage
            beat={beat}
            accent={accent}
            localFrame={localFrame}
            fps={fps}
            beatFrames={beatFrames}
            isEditorial={isEditorial}
          />
          {beat.result_banner ? (
            <div
              style={{
                transform: `translateY(${interpolate(bannerSpring, [0, 1], [22, 0])}px)`,
                opacity: bannerSpring,
                padding: "18px 26px",
                borderRadius: 18,
                background: isEditorial ? "#111827" : "linear-gradient(90deg, rgba(34,211,238,0.18), rgba(251,191,36,0.18))",
                border: isEditorial ? "none" : "1.5px solid rgba(251,191,36,0.65)",
                color: isEditorial ? "#FEF08A" : "#FEF3C7",
                fontSize: 28,
                fontWeight: 800,
                textAlign: "center",
              }}
            >
              {beat.result_banner}
            </div>
          ) : null}
        </div>
      </div>

      {/* Synced kinetic subtitle banner above Douyin bottom safe zone */}
      <div
        style={{
          position: "absolute",
          left: 64,
          right: 165,
          bottom: 405,
          display: "flex",
          justifyContent: "center",
          transform: `translateY(${interpolate(subSpring, [0, 1], [24, 0])}px)`,
          opacity: subSpring,
        }}
      >
        <div
          style={{
            display: "inline-block",
            textAlign: "center",
            padding: "18px 30px",
            borderRadius: 18,
            background: isEditorial ? "#111827" : "rgba(2,6,23,0.9)",
            border: isEditorial ? "2px solid #DC2626" : `1.5px solid ${accent.border}`,
            color: "#FFFFFF",
            fontSize: 36,
            fontWeight: 800,
            lineHeight: 1.32,
            boxShadow: isEditorial ? "0 10px 26px rgba(17,24,39,0.28)" : "0 14px 36px rgba(0,0,0,0.65)",
          }}
        >
          {beat.subtitle}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const DouyinEpisode: React.FC<{
  episode: EpisodeData;
  manifest: ManifestData;
  tailSeconds?: number;
}> = ({ episode, manifest, tailSeconds = 0.08 }) => {
  const globalFrame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const isEditorial = episode.theme === "editorial";
  const durMap = new Map(manifest.beats.map((b) => [b.id, b.duration]));
  let cursor = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: isEditorial ? "#FAF6EE" : "#060913" }}>
      <Audio src={staticFile("audio/bgm.wav")} volume={0.07} loop />
      {episode.beats.map((beat, idx) => {
        const sec = (durMap.get(beat.id) ?? 4.5) + tailSeconds;
        const frames = Math.max(30, Math.ceil(sec * fps));
        const from = cursor;
        cursor += frames;
        return (
          <Sequence key={beat.id} from={from} durationInFrames={frames}>
            <Audio src={staticFile(`audio/beat_${beat.id}.mp3`)} />
            <BeatScene
              beat={beat}
              beatIndex={idx}
              totalBeats={episode.beats.length}
              globalFrame={globalFrame}
              totalFrames={durationInFrames}
              beatFrames={frames}
              isEditorial={isEditorial}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
