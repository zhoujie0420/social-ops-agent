const assert = require("assert");
const recovery = require("../web/static/draft_recovery.js");

function createMemoryStorage() {
  const map = new Map();
  return {
    get length() {
      return map.size;
    },
    key(index) {
      return Array.from(map.keys())[index] ?? null;
    },
    getItem(k) {
      return map.has(k) ? map.get(k) : null;
    },
    setItem(k, v) {
      map.set(String(k), String(v));
    },
    removeItem(k) {
      map.delete(String(k));
    },
  };
}

// 1. Keying by workspace / platform / episode
assert.strictEqual(
  recovery.buildKey("brand-a", "x"),
  "soa_draft_recovery:v1:brand-a:x:current"
);
assert.strictEqual(
  recovery.buildKey("brand-a", "xiaohongshu"),
  "soa_draft_recovery:v1:brand-a:xiaohongshu:current"
);
assert.strictEqual(
  recovery.buildKey("brand-a", "douyin", "ep_004"),
  "soa_draft_recovery:v1:brand-a:douyin:ep_004"
);
assert.strictEqual(recovery.buildKey("brand-a", "douyin", ""), null);
assert.strictEqual(recovery.buildKey("brand-a", "unknown"), null);

// 2. X save, diff detection, restore, and clear
{
  const storage = createMemoryStorage();
  const serverDraft = {
    main_post: "Rates stayed sticky while depth thinned.",
    card_headline: "Macro Tape",
    card_style: "terminal_dark",
    desk_note: "Desk note",
    card_metrics: [{ label: "UST 10Y", value: "4.42%" }],
  };
  const serverState = recovery.serverDraftToEditorState("x", serverDraft);

  // Saving identical state should not store a snapshot
  const resSame = recovery.saveSnapshot(storage, {
    workspace: "default",
    platform: "x",
    data: { ...serverState },
    serverState,
  });
  assert.strictEqual(resSame.saved, false);
  assert.strictEqual(resSame.cleared, true);
  assert.strictEqual(storage.length, 0);

  // Saving modified state (even with mid-edit invalid JSON in card_metrics_raw)
  const modified = {
    ...serverState,
    main_post: "Rates stayed sticky while depth thinned into close.",
    card_metrics_raw: "[{broken json",
    // Extra secret fields must be stripped by normalizeEditorState
    webhook_url: "https://hooks.example.com/secret",
    api_key: "sk-secret-12345",
    accounts: { x: "token" },
  };
  const resSaved = recovery.saveSnapshot(storage, {
    workspace: "default",
    platform: "x",
    data: modified,
    serverState,
  });
  assert.strictEqual(resSaved.saved, true);
  assert.strictEqual(storage.length, 1);

  // Verify no secret fields were stored
  const rawStored = storage.getItem(resSaved.key);
  assert.ok(!rawStored.includes("webhook_url"));
  assert.ok(!rawStored.includes("sk-secret-12345"));
  assert.ok(!rawStored.includes("accounts"));

  // Pending recovery offered when server draft differs
  const pending = recovery.getPendingRecovery(storage, {
    workspace: "default",
    platform: "x",
    serverState,
  });
  assert.ok(pending);
  assert.strictEqual(pending.data.main_post, modified.main_post);
  assert.strictEqual(pending.data.card_metrics_raw, "[{broken json");

  // Pending recovery auto-clears if server catches up to match snapshot
  const pendingAfterServerMatch = recovery.getPendingRecovery(storage, {
    workspace: "default",
    platform: "x",
    serverState: pending.data,
  });
  assert.strictEqual(pendingAfterServerMatch, null);
  assert.strictEqual(storage.length, 0);
}

// 3. Xiaohongshu & Douyin isolation across workspaces and episodes
{
  const storage = createMemoryStorage();
  const dyServer1 = recovery.serverDraftToEditorState("douyin", {
    title: "第一期标题",
    voice: "zh-CN-XiaoxiaoNeural",
    rate: "+28%",
    theme: "dark",
    cover: { title_line1: "封面1", title_line2: "封面2", compare: null },
    beats: [{ layout: "cards", headline: "开场", narration: "口播1" }],
  });
  const dyEdited1 = {
    ...dyServer1,
    beats: [
      { layout: "cards", headline: "开场", narration: "口播1" },
      { layout: "metrics", headline: "数据", narration: "新增第二幕" },
    ],
  };

  recovery.saveSnapshot(storage, {
    workspace: "brand-a",
    platform: "douyin",
    episode: "ep_001",
    data: dyEdited1,
    serverState: dyServer1,
  });
  recovery.saveSnapshot(storage, {
    workspace: "brand-b",
    platform: "xiaohongshu",
    data: { format_id: "memo_dark", title: "Brand B 草稿", body: "正文", hashtags: "#AI", slides: "第一页" },
    serverState: recovery.serverDraftToEditorState("xiaohongshu", { title: "旧标题" }),
  });

  // Episode ep_002 in brand-a does not see ep_001 recovery
  assert.strictEqual(
    recovery.getPendingRecovery(storage, {
      workspace: "brand-a",
      platform: "douyin",
      episode: "ep_002",
      serverState: dyServer1,
    }),
    null
  );
  // Episode ep_001 in brand-a sees its recovery
  const dyPending = recovery.getPendingRecovery(storage, {
    workspace: "brand-a",
    platform: "douyin",
    episode: "ep_001",
    serverState: dyServer1,
  });
  assert.ok(dyPending);
  assert.strictEqual(dyPending.data.beats.length, 2);

  // Purging brand-a only removes brand-a snapshots, leaving brand-b untouched
  const purged = recovery.purgeWorkspaceSnapshots(storage, "brand-a");
  assert.strictEqual(purged, 1);
  assert.strictEqual(storage.length, 1);
  const bSnap = recovery.loadSnapshot(storage, { workspace: "brand-b", platform: "xiaohongshu" });
  assert.ok(bSnap);
  assert.strictEqual(bSnap.data.title, "Brand B 草稿");
}

// 4. Corrupted storage JSON is gracefully discarded
{
  const storage = createMemoryStorage();
  const key = recovery.buildKey("default", "x");
  storage.setItem(key, "{not valid json");
  assert.strictEqual(recovery.loadSnapshot(storage, { workspace: "default", platform: "x" }), null);
  assert.strictEqual(storage.getItem(key), null);
}

console.log("PASS: draft_recovery.js assertions passed");
