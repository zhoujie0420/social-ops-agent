import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const FONT_STACK =
  '"PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, BlinkMacSystemFont, sans-serif';

export interface CinematicDebate {
  option_a_label: string;
  option_a_desc: string;
  option_b_label: string;
  option_b_desc: string;
}

export interface CinematicBeat {
  id: string;
  image: string;
  zoom?: "in" | "out";
  tag: string;
  headline: string;
  highlight?: string;
  debate?: CinematicDebate;
  narration: string;
  subtitle: string;
}

export interface CinematicCoverData {
  tag: string;
  title_line1: string;
  title_line2: string;
  stat: string;
  sub: string;
  badge: string;
  image: string;
}

export interface CinematicEpisodeData {
  episode: string;
  style?: string;
  account: string;
  cover: CinematicCoverData;
  publish: {
    title: string;
    disclosure: string;
  };
  beats: CinematicBeat[];
}

export interface CinematicManifestBeat {
  id: string;
  duration: number;
  audio_path: string;
}

export interface CinematicManifestData {
  episode: string;
  total_audio_duration: number;
  beats: CinematicManifestBeat[];
}

export const CinematicCover: React.FC<{ cover: CinematicCoverData }> = ({
  cover,
}) => {
  return (
    <AbsoluteFill
      style={{
        width: 1080,
        height: 1920,
        backgroundColor: "#05070B",
        fontFamily: FONT_STACK,
        overflow: "hidden",
      }}
    >
      <Img
        src={staticFile(`scenes/${cover.image}`)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
        }}
      />
      {/* Cinematic dark gradient for high-contrast typography */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(4,7,14,0.72) 0%, rgba(4,7,14,0.28) 38%, rgba(4,7,14,0.58) 68%, rgba(4,7,14,0.92) 100%)",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 230,
          left: 64,
          right: 64,
          bottom: 360,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          alignItems: "center",
          textAlign: "center",
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            padding: "12px 30px",
            borderRadius: 999,
            background: "rgba(245,158,11,0.92)",
            color: "#090D16",
            fontSize: 32,
            fontWeight: 900,
            boxShadow: "0 10px 28px rgba(0,0,0,0.45)",
          }}
        >
          {cover.tag}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <div
            style={{
              fontSize: 96,
              fontWeight: 900,
              lineHeight: 1.12,
              color: "#FFFFFF",
              textShadow: "0 8px 30px rgba(0,0,0,0.9)",
            }}
          >
            {cover.title_line1}
          </div>
          <div
            style={{
              fontSize: 92,
              fontWeight: 900,
              lineHeight: 1.12,
              color: "#FBBF24",
              textShadow: "0 8px 30px rgba(0,0,0,0.95)",
            }}
          >
            {cover.title_line2}
          </div>
          <div
            style={{
              marginTop: 10,
              alignSelf: "center",
              padding: "14px 30px",
              borderRadius: 16,
              background: "rgba(9,13,22,0.82)",
              border: "2px solid rgba(251,191,36,0.75)",
              color: "#FEF3C7",
              fontSize: 34,
              fontWeight: 800,
            }}
          >
            {cover.stat}
          </div>
        </div>

        <div
          style={{
            padding: "10px 24px",
            borderRadius: 999,
            background: "rgba(0,0,0,0.6)",
            border: "1px solid rgba(255,255,255,0.22)",
            fontSize: 24,
            color: "#E2E8F0",
            fontWeight: 600,
          }}
        >
          {cover.badge}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const BeatScene: React.FC<{
  beat: CinematicBeat;
  durationFrames: number;
  index: number;
  total: number;
}> = ({ beat, durationFrames, index, total }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const scale =
    beat.zoom === "out"
      ? interpolate(frame, [0, durationFrames], [1.1, 1.0], {
          extrapolateRight: "clamp",
        })
      : interpolate(frame, [0, durationFrames], [1.0, 1.1], {
          extrapolateRight: "clamp",
        });

  const translateY = interpolate(
    frame,
    [0, durationFrames],
    beat.zoom === "out" ? [-14, 10] : [10, -14],
    { extrapolateRight: "clamp" }
  );

  const enter = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 140, mass: 0.8 },
  });

  const headlineY = interpolate(enter, [0, 1], [36, 0]);
  const headlineOpacity = interpolate(enter, [0, 1], [0, 1]);

  return (
    <AbsoluteFill
      style={{
        width: 1080,
        height: 1920,
        backgroundColor: "#05070B",
        fontFamily: FONT_STACK,
        overflow: "hidden",
      }}
    >
      {/* Full-bleed photorealistic scene with smooth Ken Burns motion */}
      <Img
        src={staticFile(`scenes/${beat.image}`)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${scale}) translateY(${translateY}px)`,
        }}
      />

      {/* Cinematic top & bottom gradient scrims for crisp readability */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(4,7,14,0.78) 0%, rgba(4,7,14,0.18) 36%, rgba(4,7,14,0.22) 58%, rgba(4,7,14,0.88) 100%)",
        }}
      />

      {/* Top safe-zone header (below 190px, left 64px, right 165px) */}
      <div
        style={{
          position: "absolute",
          top: 195,
          left: 64,
          right: 165,
          display: "flex",
          flexDirection: "column",
          gap: 18,
          opacity: headlineOpacity,
          transform: `translateY(${headlineY}px)`,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              padding: "10px 24px",
              borderRadius: 999,
              background: "rgba(245,158,11,0.92)",
              color: "#090D16",
              fontSize: 28,
              fontWeight: 900,
              boxShadow: "0 6px 20px rgba(0,0,0,0.4)",
            }}
          >
            {beat.tag}
          </div>
          <div
            style={{
              padding: "8px 18px",
              borderRadius: 999,
              background: "rgba(0,0,0,0.55)",
              border: "1px solid rgba(255,255,255,0.25)",
              color: "#E2E8F0",
              fontSize: 22,
              fontWeight: 700,
            }}
          >
            AI 辅助生成 · {index + 1}/{total}
          </div>
        </div>

        <div
          style={{
            fontSize: 64,
            fontWeight: 900,
            lineHeight: 1.18,
            color: "#FFFFFF",
            textShadow: "0 6px 24px rgba(0,0,0,0.9)",
          }}
        >
          {beat.headline}
        </div>

        {beat.highlight ? (
          <div
            style={{
              alignSelf: "flex-start",
              padding: "12px 24px",
              borderRadius: 14,
              background: "rgba(9,13,22,0.78)",
              borderLeft: "6px solid #FBBF24",
              color: "#FDE68A",
              fontSize: 34,
              fontWeight: 800,
              lineHeight: 1.3,
              boxShadow: "0 8px 24px rgba(0,0,0,0.45)",
            }}
          >
            {beat.highlight}
          </div>
        ) : null}
      </div>

      {/* Debate A vs B cards if final CTA beat */}
      {beat.debate ? (
        <div
          style={{
            position: "absolute",
            bottom: 560,
            left: 64,
            right: 165,
            display: "flex",
            flexDirection: "column",
            gap: 18,
            opacity: headlineOpacity,
            transform: `translateY(${headlineY}px)`,
          }}
        >
          <div
            style={{
              padding: "24px 28px",
              borderRadius: 22,
              background: "rgba(6, 78, 59, 0.88)",
              border: "2.5px solid #34D399",
              boxShadow: "0 12px 30px rgba(0,0,0,0.5)",
            }}
          >
            <div style={{ fontSize: 36, fontWeight: 900, color: "#6EE7B7" }}>
              {beat.debate.option_a_label}
            </div>
            <div
              style={{
                marginTop: 6,
                fontSize: 28,
                fontWeight: 700,
                color: "#ECFDF5",
              }}
            >
              {beat.debate.option_a_desc}
            </div>
          </div>

          <div
            style={{
              padding: "24px 28px",
              borderRadius: 22,
              background: "rgba(127, 29, 29, 0.88)",
              border: "2.5px solid #F87171",
              boxShadow: "0 12px 30px rgba(0,0,0,0.5)",
            }}
          >
            <div style={{ fontSize: 36, fontWeight: 900, color: "#FCA5A5" }}>
              {beat.debate.option_b_label}
            </div>
            <div
              style={{
                marginTop: 6,
                fontSize: 28,
                fontWeight: 700,
                color: "#FEF2F2",
              }}
            >
              {beat.debate.option_b_desc}
            </div>
          </div>
        </div>
      ) : null}

      {/* Bottom subtitle bar above Douyin 400px safe zone */}
      <div
        style={{
          position: "absolute",
          bottom: 410,
          left: 64,
          right: 165,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            padding: "18px 28px",
            borderRadius: 18,
            background: "rgba(5, 8, 16, 0.84)",
            border: "1.5px solid rgba(255,255,255,0.2)",
            color: "#FFFFFF",
            fontSize: 36,
            fontWeight: 800,
            lineHeight: 1.38,
            textAlign: "center",
            textShadow: "0 2px 8px rgba(0,0,0,0.8)",
          }}
        >
          {beat.subtitle}
        </div>
      </div>

      {/* Audio for this beat */}
      <Audio src={staticFile(`audio/beat_${beat.id}.mp3`)} />
    </AbsoluteFill>
  );
};

export const CinematicEpisode: React.FC<{
  episode: CinematicEpisodeData;
  manifest: CinematicManifestData;
  tailSeconds: number;
}> = ({ episode, manifest, tailSeconds }) => {
  const { fps } = useVideoConfig();
  const durMap = new Map(manifest.beats.map((b) => [b.id, b.duration]));

  let cursor = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#05070B" }}>
      <Audio src={staticFile("audio/bgm.wav")} volume={0.18} />
      {episode.beats.map((beat, idx) => {
        const sec = (durMap.get(beat.id) ?? 5.0) + tailSeconds;
        const durationInFrames = Math.max(30, Math.ceil(sec * fps));
        const from = cursor;
        cursor += durationInFrames;
        return (
          <Sequence key={beat.id} from={from} durationInFrames={durationInFrames}>
            <BeatScene
              beat={beat}
              durationFrames={durationInFrames}
              index={idx}
              total={episode.beats.length}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
