import React from "react";
import { AbsoluteFill } from "remotion";
import { CoverData } from "../types";

const FONT_STACK =
  '"PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, BlinkMacSystemFont, sans-serif';

export const Cover: React.FC<{ cover: CoverData }> = ({ cover }) => {
  const isEditorial = cover.theme === "editorial";

  if (isEditorial) {
    return (
      <AbsoluteFill
        style={{
          width: 1080,
          height: 1920,
          background:
            "radial-gradient(900px 680px at 85% 15%, rgba(220,38,38,0.09), transparent 60%), radial-gradient(820px 620px at 15% 85%, rgba(217,119,6,0.08), transparent 60%), #FAF6EE",
          fontFamily: FONT_STACK,
          color: "#111827",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundImage:
              "linear-gradient(rgba(17,24,39,0.04) 1px, transparent 1px)",
            backgroundSize: "100% 48px",
          }}
        />
        <div
          style={{
            position: "absolute",
            top: 240,
            left: 64,
            right: 64,
            bottom: 400,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            textAlign: "center",
            gap: 30,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 12,
              padding: "14px 32px",
              borderRadius: 999,
              background: "#DC2626",
              color: "#FFFFFF",
              fontSize: 32,
              fontWeight: 900,
              boxShadow: "0 10px 24px rgba(220,38,38,0.28)",
            }}
          >
            {cover.tag}
          </div>

          <div
            style={{
              fontSize: 96,
              fontWeight: 900,
              lineHeight: 1.12,
              color: "#0F172A",
              letterSpacing: -1,
            }}
          >
            {cover.title_line1}
          </div>

          <div
            style={{
              fontSize: 88,
              fontWeight: 900,
              lineHeight: 1.14,
              color: "#DC2626",
              padding: "8px 24px",
              background: "rgba(254,226,226,0.75)",
              borderRadius: 20,
              border: "3px solid #DC2626",
            }}
          >
            {cover.title_line2}
          </div>

          {cover.compare ? (
            <div
              style={{
                width: "100%",
                display: "grid",
                gridTemplateColumns: "1fr 1fr",
                gap: 18,
              }}
            >
              <div
                style={{
                  padding: "22px 20px",
                  borderRadius: 22,
                  background: "#FFFFFF",
                  border: "3px solid #111827",
                  boxShadow: "6px 6px 0px #111827",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div style={{ fontSize: 26, fontWeight: 800, color: "#4B5563" }}>
                  {cover.compare.before_label}
                </div>
                <div style={{ fontSize: 52, fontWeight: 900, color: "#111827", lineHeight: 1.1 }}>
                  {cover.compare.before_value}
                </div>
              </div>
              <div
                style={{
                  padding: "22px 20px",
                  borderRadius: 22,
                  background: "#FEF2F2",
                  border: "3px solid #DC2626",
                  boxShadow: "6px 6px 0px #DC2626",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div style={{ fontSize: 26, fontWeight: 800, color: "#B91C1C" }}>
                  {cover.compare.after_label}
                </div>
                <div style={{ fontSize: 52, fontWeight: 900, color: "#DC2626", lineHeight: 1.1 }}>
                  {cover.compare.after_value}
                </div>
              </div>
            </div>
          ) : null}

          {cover.stat ? (
            <div
              style={{
                padding: "16px 34px",
                borderRadius: 16,
                background: "#111827",
                color: "#FEF08A",
                fontSize: 36,
                fontWeight: 900,
                lineHeight: 1.3,
                boxShadow: "0 10px 24px rgba(17,24,39,0.22)",
              }}
            >
              {cover.stat}
            </div>
          ) : null}

          <div
            style={{
              marginTop: 4,
              padding: "28px 36px",
              borderRadius: 24,
              background: "#FFFFFF",
              border: "2.5px solid #111827",
              boxShadow: "8px 8px 0px rgba(17,24,39,0.12)",
              fontSize: 35,
              fontWeight: 700,
              color: "#1F2937",
              lineHeight: 1.4,
            }}
          >
            {cover.sub}
          </div>

          <div
            style={{
              padding: "10px 24px",
              borderRadius: 12,
              background: "rgba(17,24,39,0.08)",
              border: "1px solid rgba(17,24,39,0.2)",
              fontSize: 24,
              color: "#4B5563",
              fontWeight: 700,
            }}
          >
            {cover.badge} · 热点深扒
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill
      style={{
        width: 1080,
        height: 1920,
        background:
          "radial-gradient(920px 720px at 22% 20%, rgba(34,211,238,0.28), transparent 65%), radial-gradient(840px 680px at 80% 74%, rgba(251,191,36,0.16), transparent 65%), linear-gradient(165deg, #060913 0%, #0B1224 55%, #070B16 100%)",
        fontFamily: FONT_STACK,
        color: "#F8FAFC",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px)",
          backgroundSize: "54px 54px",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 240,
          left: 64,
          right: 64,
          bottom: 400,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "center",
          textAlign: "center",
          gap: 32,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            padding: "14px 32px",
            borderRadius: 999,
            background: "rgba(34,211,238,0.16)",
            border: "2px solid rgba(34,211,238,0.5)",
            color: "#22D3EE",
            fontSize: 32,
            fontWeight: 800,
          }}
        >
          <span
            style={{
              width: 12,
              height: 12,
              borderRadius: "50%",
              background: "#22D3EE",
              boxShadow: "0 0 14px #22D3EE",
            }}
          />
          {cover.tag}
        </div>

        <div
          style={{
            fontSize: 98,
            fontWeight: 900,
            lineHeight: 1.12,
            color: "#FFFFFF",
            letterSpacing: -1,
            textShadow: "0 12px 40px rgba(0,0,0,0.6)",
          }}
        >
          {cover.title_line1}
        </div>

        <div
          style={{
            fontSize: 88,
            fontWeight: 900,
            lineHeight: 1.14,
            background: "linear-gradient(90deg, #22D3EE, #FBBF24)",
            WebkitBackgroundClip: "text",
            color: "transparent",
          }}
        >
          {cover.title_line2}
        </div>

        {cover.compare ? (
          <div
            style={{
              width: "100%",
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 18,
            }}
          >
            <div
              style={{
                padding: "22px 20px",
                borderRadius: 22,
                background: "rgba(239,68,68,0.14)",
                border: "2px solid rgba(248,113,113,0.55)",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ fontSize: 26, fontWeight: 800, color: "#FCA5A5" }}>
                {cover.compare.before_label}
              </div>
              <div style={{ fontSize: 54, fontWeight: 900, color: "#FECACA", lineHeight: 1.1 }}>
                {cover.compare.before_value}
              </div>
            </div>
            <div
              style={{
                padding: "22px 20px",
                borderRadius: 22,
                background: "linear-gradient(135deg, rgba(34,211,238,0.22), rgba(251,191,36,0.18))",
                border: "2.5px solid rgba(34,211,238,0.85)",
                boxShadow: "0 12px 32px rgba(34,211,238,0.22)",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ fontSize: 26, fontWeight: 800, color: "#67E8F9" }}>
                {cover.compare.after_label}
              </div>
              <div style={{ fontSize: 54, fontWeight: 900, color: "#FDE68A", lineHeight: 1.1 }}>
                {cover.compare.after_value}
              </div>
            </div>
          </div>
        ) : null}

        {cover.stat ? (
          <div
            style={{
              padding: "16px 34px",
              borderRadius: 18,
              background: "linear-gradient(90deg, rgba(251,191,36,0.24), rgba(34,211,238,0.22))",
              border: "2px solid rgba(251,191,36,0.8)",
              color: "#FDE68A",
              fontSize: 36,
              fontWeight: 900,
              lineHeight: 1.3,
              boxShadow: "0 10px 30px rgba(251,191,36,0.18)",
            }}
          >
            {cover.stat}
          </div>
        ) : null}

        <div
          style={{
            marginTop: 8,
            padding: "30px 40px",
            borderRadius: 26,
            background: "rgba(15,23,42,0.88)",
            border: "1.5px solid rgba(148,163,184,0.3)",
            fontSize: 36,
            fontWeight: 700,
            color: "#E2E8F0",
            lineHeight: 1.4,
          }}
        >
          {cover.sub}
        </div>

        <div
          style={{
            padding: "10px 24px",
            borderRadius: 12,
            background: "rgba(15,23,42,0.82)",
            border: "1px solid rgba(148,163,184,0.26)",
            fontSize: 24,
            color: "#94A3B8",
            fontWeight: 600,
          }}
        >
          {cover.badge} · AI Automation Lab
        </div>
      </div>
    </AbsoluteFill>
  );
};
