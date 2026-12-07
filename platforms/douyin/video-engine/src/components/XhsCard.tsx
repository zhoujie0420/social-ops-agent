import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { XhsDeckData, XhsSlideData } from "../types";

const FONT_STACK =
  '"PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, BlinkMacSystemFont, sans-serif';

const ACCENT_MAP = {
  cyan: {
    primary: "#22D3EE",
    soft: "rgba(34,211,238,0.16)",
    border: "rgba(34,211,238,0.48)",
    glow: "rgba(34,211,238,0.26)",
  },
  amber: {
    primary: "#FBBF24",
    soft: "rgba(251,191,36,0.16)",
    border: "rgba(251,191,36,0.52)",
    glow: "rgba(251,191,36,0.24)",
  },
  violet: {
    primary: "#A78BFA",
    soft: "rgba(167,139,250,0.16)",
    border: "rgba(167,139,250,0.48)",
    glow: "rgba(167,139,250,0.24)",
  },
};

const SlideContent: React.FC<{ slide: XhsSlideData }> = ({ slide }) => {
  const accent = ACCENT_MAP[slide.accent ?? "cyan"];

  if (slide.layout === "cover") {
    return (
      <div
        style={{
          flex: 1,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 30,
        }}
      >
        {slide.tag ? (
          <div style={{ display: "flex" }}>
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 12,
                padding: "12px 28px",
                borderRadius: 999,
                background: accent.soft,
                border: `2px solid ${accent.border}`,
                color: accent.primary,
                fontSize: 30,
                fontWeight: 800,
              }}
            >
              <span
                style={{
                  width: 12,
                  height: 12,
                  borderRadius: "50%",
                  background: accent.primary,
                  boxShadow: `0 0 14px ${accent.primary}`,
                }}
              />
              {slide.tag}
            </div>
          </div>
        ) : null}

        <div
          style={{
            fontSize: 92,
            fontWeight: 900,
            lineHeight: 1.12,
            color: "#FFFFFF",
            letterSpacing: -1.5,
            textShadow: "0 10px 32px rgba(0,0,0,0.55)",
          }}
        >
          {slide.headline}
        </div>

        {slide.headline_highlight ? (
          <div
            style={{
              fontSize: 82,
              fontWeight: 900,
              lineHeight: 1.15,
              background: "linear-gradient(90deg, #22D3EE 0%, #FBBF24 100%)",
              WebkitBackgroundClip: "text",
              color: "transparent",
              letterSpacing: -1,
            }}
          >
            {slide.headline_highlight}
          </div>
        ) : null}

        {slide.stat ? (
          <div
            style={{
              alignSelf: "flex-start",
              padding: "18px 34px",
              borderRadius: 20,
              background:
                "linear-gradient(90deg, rgba(251,191,36,0.22), rgba(34,211,238,0.2))",
              border: "2px solid rgba(251,191,36,0.75)",
              color: "#FDE68A",
              fontSize: 36,
              fontWeight: 900,
              lineHeight: 1.3,
              boxShadow: "0 12px 32px rgba(251,191,36,0.16)",
            }}
          >
            {slide.stat}
          </div>
        ) : null}

        {slide.sub ? (
          <div
            style={{
              padding: "26px 32px",
              borderRadius: 24,
              background: "rgba(15,23,42,0.86)",
              border: "1.5px solid rgba(148,163,184,0.28)",
              fontSize: 33,
              fontWeight: 700,
              color: "#E2E8F0",
              lineHeight: 1.45,
            }}
          >
            {slide.sub}
          </div>
        ) : null}

        {slide.bullets && slide.bullets.length > 0 ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16 }}>
            {slide.bullets.map((b, i) => (
              <div
                key={i}
                style={{
                  padding: "12px 22px",
                  borderRadius: 14,
                  background: "rgba(30,41,59,0.85)",
                  border: "1px solid rgba(148,163,184,0.25)",
                  color: "#CBD5E1",
                  fontSize: 26,
                  fontWeight: 700,
                }}
              >
                {b}
              </div>
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  if (slide.layout === "ab_compare" && slide.left && slide.right) {
    const cols = [
      { data: slide.left, win: true },
      { data: slide.right, win: false },
    ];
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 28 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {slide.tag ? (
            <div style={{ color: accent.primary, fontSize: 28, fontWeight: 800 }}>
              {slide.tag}
            </div>
          ) : null}
          <div
            style={{
              fontSize: 60,
              fontWeight: 900,
              lineHeight: 1.18,
              color: "#FFFFFF",
            }}
          >
            {slide.headline}
          </div>
        </div>

        <div style={{ display: "flex", gap: 24, flex: 1 }}>
          {cols.map(({ data, win }, idx) => (
            <div
              key={idx}
              style={{
                flex: 1,
                borderRadius: 28,
                padding: "32px 28px",
                background: win
                  ? "linear-gradient(180deg, rgba(34,211,238,0.18) 0%, rgba(15,23,42,0.94) 55%)"
                  : "linear-gradient(180deg, rgba(239,68,68,0.12) 0%, rgba(15,23,42,0.82) 55%)",
                border: win
                  ? "2.5px solid rgba(34,211,238,0.75)"
                  : "1.5px solid rgba(248,113,113,0.42)",
                display: "flex",
                flexDirection: "column",
                gap: 20,
              }}
            >
              {data.badge ? (
                <div
                  style={{
                    alignSelf: "flex-start",
                    padding: "8px 18px",
                    borderRadius: 999,
                    background: win
                      ? "rgba(34,211,238,0.2)"
                      : "rgba(239,68,68,0.18)",
                    color: win ? "#22D3EE" : "#FCA5A5",
                    fontSize: 24,
                    fontWeight: 800,
                  }}
                >
                  {data.badge}
                </div>
              ) : null}

              <div
                style={{
                  fontSize: 34,
                  fontWeight: 900,
                  color: win ? "#FFFFFF" : "#CBD5E1",
                  lineHeight: 1.25,
                }}
              >
                {data.title}
              </div>

              <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                <span
                  style={{
                    fontSize: 84,
                    fontWeight: 900,
                    lineHeight: 1,
                    color: win ? "#FBBF24" : "#F87171",
                  }}
                >
                  {data.highlight}
                </span>
                <span
                  style={{
                    fontSize: 28,
                    fontWeight: 800,
                    color: win ? "#FDE68A" : "#FCA5A5",
                  }}
                >
                  {data.unit}
                </span>
              </div>

              <div
                style={{
                  height: 2,
                  background: win
                    ? "rgba(34,211,238,0.28)"
                    : "rgba(148,163,184,0.18)",
                }}
              />

              <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                {data.points.map((pt, i) => (
                  <div
                    key={i}
                    style={{
                      fontSize: 27,
                      fontWeight: 700,
                      color: win ? "#E2E8F0" : "#94A3B8",
                      lineHeight: 1.4,
                    }}
                  >
                    {win ? "✦ " : "· "}
                    {pt}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        {slide.verdict ? (
          <div
            style={{
              padding: "24px 30px",
              borderRadius: 22,
              background:
                "linear-gradient(90deg, rgba(251,191,36,0.18), rgba(34,211,238,0.16))",
              border: "2px solid rgba(251,191,36,0.55)",
              fontSize: 30,
              fontWeight: 800,
              color: "#FEF3C7",
              lineHeight: 1.4,
            }}
          >
            {slide.verdict}
          </div>
        ) : null}
      </div>
    );
  }

  if (slide.layout === "workflow" && slide.steps) {
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 26 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {slide.tag ? (
            <div style={{ color: accent.primary, fontSize: 28, fontWeight: 800 }}>
              {slide.tag}
            </div>
          ) : null}
          <div
            style={{
              fontSize: 58,
              fontWeight: 900,
              lineHeight: 1.18,
              color: "#FFFFFF",
            }}
          >
            {slide.headline}
          </div>
        </div>

        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            gap: 18,
          }}
        >
          {slide.steps.map((st, idx) => (
            <div
              key={idx}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 24,
                padding: "24px 28px",
                borderRadius: 24,
                background: "rgba(15,23,42,0.88)",
                border: "1.5px solid rgba(34,211,238,0.32)",
                boxShadow: "0 10px 26px rgba(0,0,0,0.28)",
              }}
            >
              <div
                style={{
                  width: 82,
                  height: 82,
                  borderRadius: 20,
                  background:
                    "linear-gradient(135deg, rgba(34,211,238,0.28), rgba(251,191,36,0.2))",
                  border: "2px solid rgba(34,211,238,0.6)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 34,
                  fontWeight: 900,
                  color: "#22D3EE",
                  flexShrink: 0,
                }}
              >
                {st.num}
              </div>
              <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                  <span style={{ fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>
                    {st.title}
                  </span>
                  {st.badge ? (
                    <span
                      style={{
                        padding: "4px 14px",
                        borderRadius: 999,
                        background: "rgba(251,191,36,0.18)",
                        border: "1px solid rgba(251,191,36,0.5)",
                        color: "#FDE68A",
                        fontSize: 21,
                        fontWeight: 800,
                      }}
                    >
                      {st.badge}
                    </span>
                  ) : null}
                </div>
                <div
                  style={{
                    fontSize: 26,
                    fontWeight: 600,
                    color: "#CBD5E1",
                    lineHeight: 1.38,
                  }}
                >
                  {st.desc}
                </div>
              </div>
            </div>
          ))}
        </div>

        {slide.footer_note ? (
          <div
            style={{
              padding: "20px 28px",
              borderRadius: 18,
              background: "rgba(34,211,238,0.12)",
              border: "1.5px solid rgba(34,211,238,0.38)",
              color: "#CFFAFE",
              fontSize: 27,
              fontWeight: 800,
            }}
          >
            {slide.footer_note}
          </div>
        ) : null}
      </div>
    );
  }

  if (slide.layout === "features" && slide.items) {
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 26 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {slide.tag ? (
            <div style={{ color: accent.primary, fontSize: 28, fontWeight: 800 }}>
              {slide.tag}
            </div>
          ) : null}
          <div
            style={{
              fontSize: 58,
              fontWeight: 900,
              lineHeight: 1.18,
              color: "#FFFFFF",
            }}
          >
            {slide.headline}
          </div>
        </div>

        <div
          style={{
            flex: 1,
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 22,
          }}
        >
          {slide.items.map((it, idx) => (
            <div
              key={idx}
              style={{
                borderRadius: 26,
                padding: "30px 26px",
                background: "rgba(15,23,42,0.88)",
                border: "1.5px solid rgba(148,163,184,0.28)",
                display: "flex",
                flexDirection: "column",
                gap: 16,
              }}
            >
              <div
                style={{
                  width: 68,
                  height: 68,
                  borderRadius: 18,
                  background: accent.soft,
                  border: `1.5px solid ${accent.border}`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 34,
                }}
              >
                {it.icon}
              </div>
              <div
                style={{
                  fontSize: 34,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.25,
                }}
              >
                {it.title}
              </div>
              <div
                style={{
                  fontSize: 26,
                  fontWeight: 600,
                  color: "#CBD5E1",
                  lineHeight: 1.45,
                }}
              >
                {it.desc}
              </div>
            </div>
          ))}
        </div>

        {slide.footer_note ? (
          <div
            style={{
              padding: "20px 28px",
              borderRadius: 18,
              background: "rgba(167,139,250,0.14)",
              border: "1.5px solid rgba(167,139,250,0.42)",
              color: "#EDE9FE",
              fontSize: 27,
              fontWeight: 800,
            }}
          >
            {slide.footer_note}
          </div>
        ) : null}
      </div>
    );
  }

  // Default / CTA layout
  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 26 }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {slide.tag ? (
          <div style={{ color: "#FBBF24", fontSize: 28, fontWeight: 800 }}>
            {slide.tag}
          </div>
        ) : null}
        <div
          style={{
            fontSize: 60,
            fontWeight: 900,
            lineHeight: 1.18,
            color: "#FFFFFF",
          }}
        >
          {slide.headline}
        </div>
        {slide.sub ? (
          <div style={{ fontSize: 28, fontWeight: 600, color: "#CBD5E1", lineHeight: 1.4 }}>
            {slide.sub}
          </div>
        ) : null}
      </div>

      {slide.tiers && slide.tiers.length > 0 ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 18, flex: 1 }}>
          {slide.tiers.map((tier, idx) => (
            <div
              key={idx}
              style={{
                borderRadius: 24,
                padding: "26px 30px",
                background: tier.highlight
                  ? "linear-gradient(90deg, rgba(34,211,238,0.2), rgba(251,191,36,0.16))"
                  : "rgba(15,23,42,0.88)",
                border: tier.highlight
                  ? "2.5px solid rgba(251,191,36,0.78)"
                  : "1.5px solid rgba(148,163,184,0.28)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 24,
              }}
            >
              <div style={{ display: "flex", flexDirection: "column", gap: 8, flex: 1 }}>
                <div style={{ fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>
                  {tier.name}
                </div>
                <div style={{ fontSize: 25, fontWeight: 600, color: "#CBD5E1", lineHeight: 1.4 }}>
                  {tier.desc}
                </div>
              </div>
              <div
                style={{
                  fontSize: 48,
                  fontWeight: 900,
                  color: tier.highlight ? "#FBBF24" : "#22D3EE",
                  whiteSpace: "nowrap",
                }}
              >
                {tier.price}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {slide.cta_action ? (
        <div
          style={{
            padding: "26px 32px",
            borderRadius: 22,
            background: "linear-gradient(90deg, #22D3EE, #FBBF24)",
            color: "#060913",
            fontSize: 34,
            fontWeight: 900,
            textAlign: "center",
            boxShadow: "0 14px 36px rgba(34,211,238,0.25)",
          }}
        >
          {slide.cta_action}
        </div>
      ) : null}
    </div>
  );
};

export const XhsDeck: React.FC<{ deck: XhsDeckData }> = ({ deck }) => {
  const frame = useCurrentFrame();
  const idx = Math.min(Math.max(0, frame), deck.slides.length - 1);
  const slide = deck.slides[idx];
  const total = deck.slides.length;
  const pageNum = `${String(idx + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;

  return (
    <AbsoluteFill
      style={{
        width: 1080,
        height: 1440,
        background:
          "radial-gradient(860px 640px at 18% 16%, rgba(34,211,238,0.24), transparent 65%), radial-gradient(780px 640px at 84% 82%, rgba(251,191,36,0.16), transparent 65%), linear-gradient(165deg, #060913 0%, #0B1224 55%, #070B16 100%)",
        fontFamily: FONT_STACK,
        color: "#F8FAFC",
        overflow: "hidden",
      }}
    >
      {/* Subtle blueprint grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px)",
          backgroundSize: "48px 48px",
        }}
      />

      {/* Safe container */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          padding: "56px 64px 52px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          gap: 32,
        }}
      >
        {/* Top bar */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              fontSize: 26,
              fontWeight: 800,
              color: "#94A3B8",
              letterSpacing: 0.5,
            }}
          >
            <span
              style={{
                width: 10,
                height: 10,
                borderRadius: "50%",
                background: "#22D3EE",
              }}
            />
            {deck.brand}
          </div>
          <div
            style={{
              padding: "8px 20px",
              borderRadius: 999,
              background: "rgba(15,23,42,0.82)",
              border: "1px solid rgba(148,163,184,0.3)",
              fontSize: 24,
              fontWeight: 800,
              color: "#E2E8F0",
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {pageNum}
          </div>
        </div>

        {/* Main Slide Body */}
        <SlideContent slide={slide} />

        {/* Footer */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            paddingTop: 12,
            borderTop: "1px solid rgba(148,163,184,0.18)",
            fontSize: 22,
            color: "#64748B",
            fontWeight: 600,
          }}
        >
          <span>{deck.disclosure}</span>
          <span>左滑看完整拆解 →</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
