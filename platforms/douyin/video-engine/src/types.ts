export interface CoverCompare {
  before_label: string;
  before_value: string;
  after_label: string;
  after_value: string;
}

export interface CoverData {
  theme?: "dark" | "editorial";
  tag: string;
  title_line1: string;
  title_line2: string;
  stat?: string;
  compare?: CoverCompare;
  sub: string;
  badge: string;
}

export interface NewsQuoteItem {
  source: string;
  quote: string;
  tag?: string;
}

export interface BeatCard {
  badge: string;
  title: string;
  desc: string;
}

export interface BeatGridItem {
  icon: string;
  title: string;
  desc: string;
}

export interface BeatMetric {
  label: string;
  value: string;
  sub: string;
}

export interface CompareCol {
  badge?: string;
  title: string;
  highlight: string;
  unit: string;
  points: string[];
}

export interface BeatData {
  id: string;
  section: string;
  accent?: "cyan" | "amber" | "violet" | "crimson";
  hook_tag?: string;
  headline: string;
  layout: "hero_terminal" | "news_quotes" | "cards" | "grid2x2" | "metrics" | "comparison" | "hero_cta";
  terminal_title?: string;
  terminal_lines?: string[];
  quotes?: NewsQuoteItem[];
  cards?: BeatCard[];
  items?: BeatGridItem[];
  metrics?: BeatMetric[];
  left?: CompareCol;
  right?: CompareCol;
  cta_badge?: string;
  cta_title?: string;
  cta_points?: string[];
  result_banner?: string;
  narration: string;
  subtitle: string;
}

export interface EpisodeData {
  episode: string;
  theme?: "dark" | "editorial";
  account: string;
  cover: CoverData;
  publish: {
    title: string;
    disclosure: string;
  };
  beats: BeatData[];
}

export interface ManifestBeat {
  id: string;
  duration: number;
  audio_path: string;
  frame_path: string;
  narration: string;
}

export interface ManifestData {
  episode: string;
  voice: string;
  rate: string;
  total_audio_duration: number;
  beats: ManifestBeat[];
}

export interface XhsStepItem {
  num: string;
  title: string;
  desc: string;
  badge?: string;
}

export interface XhsTierItem {
  name: string;
  price: string;
  desc: string;
  highlight?: boolean;
}

export interface XhsSlideData {
  id: string;
  layout: "cover" | "ab_compare" | "workflow" | "features" | "cta";
  accent?: "cyan" | "amber" | "violet";
  tag?: string;
  headline: string;
  headline_highlight?: string;
  sub?: string;
  stat?: string;
  bullets?: string[];
  left?: CompareCol;
  right?: CompareCol;
  verdict?: string;
  steps?: XhsStepItem[];
  items?: BeatGridItem[];
  tiers?: XhsTierItem[];
  cta_action?: string;
  footer_note?: string;
}

export interface XhsDeckData {
  deck_id: string;
  brand: string;
  disclosure: string;
  slides: XhsSlideData[];
}
