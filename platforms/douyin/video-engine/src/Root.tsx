import React from "react";
import { Composition } from "remotion";
import episodeData from "./data/episode.json";
import manifestData from "./data/manifest.json";
import xhsDeckData from "./data/xhs_deck.json";
import cinematicEpisodeData from "./data/cinematic_episode.json";
import cinematicManifestData from "./data/cinematic_manifest.json";
import { Cover } from "./components/Cover";
import { DouyinEpisode } from "./components/DouyinEpisode";
import { XhsDeck } from "./components/XhsCard";
import {
  CinematicCover,
  CinematicEpisode,
  CinematicEpisodeData,
  CinematicManifestData,
} from "./components/CinematicEpisode";
import { EpisodeData, ManifestData, XhsDeckData } from "./types";

const FPS = 30;
const TAIL_SECONDS = 0.08;

const ep = episodeData as EpisodeData;
const mf = manifestData as ManifestData;
const xhsDeck = xhsDeckData as XhsDeckData;
const cinEp = cinematicEpisodeData as CinematicEpisodeData;
const cinMf = cinematicManifestData as CinematicManifestData;

const durMap = new Map(mf.beats.map((b) => [b.id, b.duration]));
const totalFrames = ep.beats.reduce((acc, beat) => {
  const sec = (durMap.get(beat.id) ?? 4.5) + TAIL_SECONDS;
  return acc + Math.max(30, Math.ceil(sec * FPS));
}, 0);

const cinDurMap = new Map(cinMf.beats.map((b) => [b.id, b.duration]));
const cinTotalFrames = cinEp.beats.reduce((acc, beat) => {
  const sec = (cinDurMap.get(beat.id) ?? 5.0) + TAIL_SECONDS;
  return acc + Math.max(30, Math.ceil(sec * FPS));
}, 0);

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="DouyinEpisode"
        component={DouyinEpisode}
        durationInFrames={totalFrames}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{
          episode: ep,
          manifest: mf,
          tailSeconds: TAIL_SECONDS,
        }}
        calculateMetadata={({ props }) => {
          const tail = props.tailSeconds ?? TAIL_SECONDS;
          const map = new Map(props.manifest.beats.map((b) => [b.id, b.duration]));
          const frames = props.episode.beats.reduce((acc, beat) => {
            const sec = (map.get(beat.id) ?? 4.5) + tail;
            return acc + Math.max(30, Math.ceil(sec * FPS));
          }, 0);
          return { durationInFrames: Math.max(30, frames) };
        }}
      />
      <Composition
        id="Cover"
        component={Cover}
        durationInFrames={1}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{
          cover: ep.cover,
        }}
      />
      <Composition
        id="XhsDeck"
        component={XhsDeck}
        durationInFrames={Math.max(1, xhsDeck.slides.length)}
        fps={1}
        width={1080}
        height={1440}
        defaultProps={{
          deck: xhsDeck,
        }}
        calculateMetadata={({ props }) => ({
          durationInFrames: Math.max(1, props.deck.slides.length),
        })}
      />
      <Composition
        id="CinematicEpisode"
        component={CinematicEpisode}
        durationInFrames={cinTotalFrames}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{
          episode: cinEp,
          manifest: cinMf,
          tailSeconds: TAIL_SECONDS,
        }}
        calculateMetadata={({ props }) => {
          const tail = props.tailSeconds ?? TAIL_SECONDS;
          const map = new Map(props.manifest.beats.map((b) => [b.id, b.duration]));
          const frames = props.episode.beats.reduce((acc, beat) => {
            const sec = (map.get(beat.id) ?? 5.0) + tail;
            return acc + Math.max(30, Math.ceil(sec * FPS));
          }, 0);
          return { durationInFrames: Math.max(30, frames) };
        }}
      />
      <Composition
        id="CinematicCover"
        component={CinematicCover}
        durationInFrames={1}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{
          cover: cinEp.cover,
        }}
      />
    </>
  );
};
