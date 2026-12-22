/* AssetRizz Riggable Character Studio — Interactive Gallery & Dynamic Rig Builder */
(() => {
  "use strict";

  const SLOTS = [
    { key: "head", label: "Head & Expressions", group: "upper" },
    { key: "body", label: "Torso / Body", group: "upper" },
    { key: "left_shoulder_cap", label: "Left Shoulder Cap", group: "arms", mirror: "right_shoulder_cap" },
    { key: "left_sleeve", label: "Left Sleeve (Mesh)", group: "arms", mirror: "right_sleeve" },
    { key: "left_upper_arm", label: "Left Upper Arm", group: "arms", mirror: "right_upper_arm" },
    { key: "left_forearm", label: "Left Forearm", group: "arms", mirror: "right_forearm" },
    { key: "left_hand", label: "Left Hand", group: "arms", mirror: "right_hand" },
    { key: "right_shoulder_cap", label: "Right Shoulder Cap", group: "arms", mirror: "left_shoulder_cap" },
    { key: "right_sleeve", label: "Right Sleeve (Mesh)", group: "arms", mirror: "left_sleeve" },
    { key: "right_upper_arm", label: "Right Upper Arm", group: "arms", mirror: "left_upper_arm" },
    { key: "right_forearm", label: "Right Forearm", group: "arms", mirror: "left_forearm" },
    { key: "right_hand", label: "Right Hand", group: "arms", mirror: "left_hand" },
    { key: "left_thigh", label: "Left Thigh", group: "legs", mirror: "right_thigh" },
    { key: "left_shin", label: "Left Shin", group: "legs", mirror: "right_shin" },
    { key: "left_foot", label: "Left Foot", group: "legs", mirror: "right_foot" },
    { key: "right_thigh", label: "Right Thigh", group: "legs", mirror: "left_thigh" },
    { key: "right_shin", label: "Right Shin", group: "legs", mirror: "left_shin" },
    { key: "right_foot", label: "Right Foot", group: "legs", mirror: "left_foot" },
  ];

  const ACC_SLOTS = [
    { key: "head_top", label: "Head / Hat", defaultScale: 0.95 },
    { key: "eyes", label: "Eyes", defaultScale: 0.72 },
    { key: "neck_acc", label: "Neck", defaultScale: 0.8 },
    { key: "back", label: "Back", defaultScale: 1.0 },
    { key: "left_hand_prop", label: "Left Hand", defaultScale: 0.75 },
    { key: "right_hand_prop", label: "Right Hand", defaultScale: 0.75 },
  ];

  const CL_SLOTS = [
    { key: "outfit", label: "Full Outfit" },
    { key: "top", label: "Top" },
    { key: "bottom", label: "Bottom" },
    { key: "shoes", label: "Shoes" },
  ];

  const ANIM_DURATIONS = {
    idle: 3.0,
    walk: 1.4,
    wave: 2.6,
    speaking: 3.2,
    typing: 2.0,
    apose: 1.0,
  };

  // --- Global State ---
  let catalog = null;
  const charById = new Map();
  const accById = new Map();
  const clById = new Map();
  const rigCache = new Map();
  const imgCache = new Map();
  const headCompositeCache = new Map();
  const sleeveTrimCache = new Map();

  let filteredChars = [];
  let galleryLimit = 60;
  let activeGroupFilter = "all";
  let activeBodyFilter = "all";
  let charSearchTerm = "";

  const state = {
    parts: {},          // slotKey -> charId
    locks: {},          // slotKey -> boolean
    symmetry: true,
    accessories: {},    // accSlot -> { id, x, y, scale, locked }
    clothing: {},       // clSlot -> { id, x, y, scale, locked }
    anim: "idle",
    expr: "auto",
    playing: true,
    speed: 1.0,
    bg: "bg-grid",
  };

  let animTime = 0;
  let lastFrameMs = performance.now();
  let pickerTargetSlot = null;
  let sharedKeyboardImg = null;
  let sharedTypingHandImg = null;

  // --- Math Helpers (exact port of rig.py) ---
  const TAU = Math.PI * 2;
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const smooth = (x) => { const c = clamp(x); return c * c * (3 - 2 * c); };
  const windowFn = (t, a, b, c, d) => smooth((t - a) / (b - a)) * (1 - smooth((t - c) / (d - c)));
  const mix = (a, b, u) => a + (b - a) * u;
  const dist = (p, q) => Math.hypot(q[0] - p[0], q[1] - p[1]);
  const angleDeg = (p, q) => (Math.atan2(q[1] - p[1], q[0] - p[0]) * 180) / Math.PI;
  const vrot = (p, deg) => {
    const a = (deg * Math.PI) / 180;
    const ca = Math.cos(a), sa = Math.sin(a);
    return [p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca];
  };

  function solveIK(a, restElbow, restEnd, target, branch, projection = 1.0) {
    const l1 = dist(a, restElbow) * projection;
    const l2 = dist(restElbow, restEnd) * projection;
    const dx = target[0] - a[0];
    const dy = target[1] - a[1];
    const raw = Math.hypot(dx, dy);
    const d = clamp(raw, Math.abs(l1 - l2) + 0.01, l1 + l2 - 0.05);
    const ux = dx / (raw || 1.0);
    const uy = dy / (raw || 1.0);
    const end = [a[0] + ux * d, a[1] + uy * d];
    const along = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d);
    const h = Math.sqrt(Math.max(0.0, l1 * l1 - along * along));
    const joint = [
      a[0] + ux * along - branch * uy * h,
      a[1] + uy * along + branch * ux * h,
    ];
    return [joint, end];
  }

  // --- Asset Loading ---
  function loadImage(url) {
    if (imgCache.has(url)) return imgCache.get(url);
    const p = new Promise((resolve) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = url;
    });
    imgCache.set(url, p);
    return p;
  }

  async function loadRig(charId) {
    if (!charId) return null;
    if (rigCache.has(charId)) return rigCache.get(charId);
    const p = fetch("assets/characters/" + encodeURIComponent(charId) + "/rig.json")
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);
    rigCache.set(charId, p);
    return p;
  }

  async function getPartImage(charId, relPath) {
    if (!charId || !relPath) return null;
    return loadImage("assets/characters/" + encodeURIComponent(charId) + "/" + relPath);
  }

  async function getHeadCanvas(charId, rig, variant) {
    const v = variant || "neutral";
    const cacheKey = charId + "::" + v;
    if (headCompositeCache.has(cacheKey)) return headCompositeCache.get(cacheKey);
    const baseSpec = rig.parts.head;
    const baseImg = await getPartImage(charId, baseSpec.path);
    if (!baseImg) return null;
    if (v === "neutral" || !rig.head_deltas || !rig.head_deltas[v]) {
      headCompositeCache.set(cacheKey, baseImg);
      return baseImg;
    }
    const delta = rig.head_deltas[v];
    const patchImg = await getPartImage(charId, delta.path);
    if (!patchImg) return baseImg;
    const off = document.createElement("canvas");
    off.width = baseImg.naturalWidth || baseImg.width;
    off.height = baseImg.naturalHeight || baseImg.height;
    const octx = off.getContext("2d");
    octx.drawImage(baseImg, 0, 0);
    octx.globalCompositeOperation = "source-atop";
    octx.drawImage(patchImg, delta.box[0], delta.box[1]);
    octx.globalCompositeOperation = "source-over";
    headCompositeCache.set(cacheKey, off);
    return off;
  }

  async function getTrimmedSleeve(charId, rig, side) {
    const key = charId + "::" + side;
    if (sleeveTrimCache.has(key)) return sleeveTrimCache.get(key);
    const rel = (rig.arm_deformation && rig.arm_deformation[side + "_texture"]) || ("sleeve-" + side + ".webp");
    const img = await getPartImage(charId, rel);
    if (!img) return null;
    const w = img.naturalWidth || img.width;
    const h = img.naturalHeight || img.height;
    const tmp = document.createElement("canvas");
    tmp.width = w;
    tmp.height = h;
    const tctx = tmp.getContext("2d");
    tctx.drawImage(img, 0, 0);
    const data = tctx.getImageData(0, 0, w, h).data;
    let x0 = w, y0 = h, x1 = 0, y1 = 0;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (data[(y * w + x) * 4 + 3] >= 8) {
          if (x < x0) x0 = x;
          if (y < y0) y0 = y;
          if (x > x1) x1 = x;
          if (y > y1) y1 = y;
        }
      }
    }
    const out = document.createElement("canvas");
    out.width = 110;
    out.height = 520;
    const octx = out.getContext("2d");
    if (x1 >= x0 && y1 >= y0) {
      octx.drawImage(img, x0, y0, x1 - x0 + 1, y1 - y0 + 1, 0, 0, 110, 520);
    } else {
      octx.drawImage(img, 0, 0, 110, 520);
    }
    sleeveTrimCache.set(key, out);
    return out;
  }

  // --- Resolved Composite Build Cache (preloads all active rigs + images) ---
  let activeResources = null;
  let resourceLoadSeq = 0;

  async function syncActiveResources() {
    const seq = ++resourceLoadSeq;
    const loadingEl = document.getElementById("stage-loading");
    if (loadingEl) loadingEl.classList.remove("hidden");

    const charIds = new Set(Object.values(state.parts).filter(Boolean));
    const rigEntries = await Promise.all(
      Array.from(charIds).map(async (id) => [id, await loadRig(id)])
    );
    const rigs = new Map(rigEntries);

    // Preload images for all 18 slots
    const slotImgs = {};
    await Promise.all(
      SLOTS.map(async (s) => {
        const cid = state.parts[s.key];
        const rig = rigs.get(cid);
        if (!rig) return;
        if (s.key === "left_sleeve") {
          slotImgs[s.key] = await getTrimmedSleeve(cid, rig, "left");
        } else if (s.key === "right_sleeve") {
          slotImgs[s.key] = await getTrimmedSleeve(cid, rig, "right");
        } else if (s.key === "head") {
          slotImgs[s.key] = await getHeadCanvas(cid, rig, "neutral");
          // Preload common visemes in background
          ["blink", "talk_a", "talk_e", "talk_ee", "talk_l", "talk_o", "talk_u", "talk_f", "talk_s", "talk_m"].forEach((v) => {
            getHeadCanvas(cid, rig, v);
          });
        } else if (rig.parts[s.key]) {
          slotImgs[s.key] = await getPartImage(cid, rig.parts[s.key].path);
        }
      })
    );

    // Preload equipped accessories & clothing
    const accImgs = {};
    await Promise.all(
      Object.entries(state.accessories).map(async ([slot, item]) => {
        if (!item || !item.id) return;
        const meta = accById.get(item.id);
        if (meta) accImgs[slot] = await loadImage(meta.path);
      })
    );
    const clImgs = {};
    await Promise.all(
      Object.entries(state.clothing).map(async ([slot, item]) => {
        if (!item || !item.id) return;
        const meta = clById.get(item.id);
        if (meta) clImgs[slot] = await loadImage(meta.path);
      })
    );

    if (seq !== resourceLoadSeq) return;
    activeResources = { rigs, slotImgs, accImgs, clImgs };
    if (loadingEl) loadingEl.classList.add("hidden");
    updateActiveChip();
  }

  // --- Affine Triangle Texturing on HTML5 Canvas ---
  function drawTexturedTriangle(ctx, img, d0, d1, d2, s0, s1, s2) {
    // Expand destination triangle slightly from centroid to prevent hairline seams
    const cx = (d0[0] + d1[0] + d2[0]) / 3;
    const cy = (d0[1] + d1[1] + d2[1]) / 3;
    const expand = (p) => {
      const dx = p[0] - cx, dy = p[1] - cy;
      const len = Math.hypot(dx, dy) || 1;
      return [p[0] + (dx / len) * 0.65, p[1] + (dy / len) * 0.65];
    };
    const e0 = expand(d0), e1 = expand(d1), e2 = expand(d2);

    const x0 = d0[0], y0 = d0[1], x1 = d1[0], y1 = d1[1], x2 = d2[0], y2 = d2[1];
    const u0 = s0[0], v0 = s0[1], u1 = s1[0], v1 = s1[1], u2 = s2[0], v2 = s2[1];
    const denom = u0 * (v1 - v2) - v0 * (u1 - u2) + (u1 * v2 - u2 * v1);
    if (Math.abs(denom) < 1e-5) return;

    const a = (x0 * (v1 - v2) - v0 * (x1 - x2) + (x1 * v2 - x2 * v1)) / denom;
    const c = (u0 * (x1 - x2) - x0 * (u1 - u2) + (u1 * x2 - u2 * x1)) / denom;
    const e = (u0 * (v1 * x2 - v2 * x1) - v0 * (u1 * x2 - u2 * x1) + x0 * (u1 * v2 - u2 * v1)) / denom;
    const b = (y0 * (v1 - v2) - v0 * (y1 - y2) + (y1 * v2 - y2 * v1)) / denom;
    const d = (u0 * (y1 - y2) - y0 * (u1 - u2) + (u1 * y2 - u2 * y1)) / denom;
    const f = (u0 * (v1 * y2 - v2 * y1) - v0 * (u1 * y2 - u2 * y1) + y0 * (u1 * v2 - u2 * v1)) / denom;

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(e0[0], e0[1]);
    ctx.lineTo(e1[0], e1[1]);
    ctx.lineTo(e2[0], e2[1]);
    ctx.closePath();
    ctx.clip();
    ctx.transform(a, b, c, d, e, f);
    ctx.drawImage(img, 0, 0);
    ctx.restore();
  }

  function drawDeformedArm(ctx, texture, rig, shoulder, elbow, wrist, scale, offsetX) {
    if (!texture) return;
    const hwTop = (rig && rig.arm_deformation && rig.arm_deformation.half_width_top) || 50;
    const hwBot = (rig && rig.arm_deformation && rig.arm_deformation.half_width_bottom) || 36;
    const ctrl = [
      2 * elbow[0] - (shoulder[0] + wrist[0]) / 2,
      2 * elbow[1] - (shoulder[1] + wrist[1]) / 2,
    ];
    const pt = (t) => {
      const u = 1 - t;
      const x = u * u * shoulder[0] + 2 * u * t * ctrl[0] + t * t * wrist[0];
      const y = u * u * shoulder[1] + 2 * u * t * ctrl[1] + t * t * wrist[1];
      const dx = 2 * (u * (ctrl[0] - shoulder[0]) + t * (wrist[0] - ctrl[0]));
      const dy = 2 * (u * (ctrl[1] - shoulder[1]) + t * (wrist[1] - ctrl[1]));
      const len = Math.hypot(dx, dy) || 1;
      const half = (hwTop + (hwBot - hwTop) * t) * scale;
      const sx = offsetX + x * scale;
      const sy = y * scale;
      return [
        [sx - (dy / len) * half, sy + (dx / len) * half],
        [sx + (dy / len) * half, sy - (dx / len) * half],
      ];
    };
    const steps = 12;
    const tw = texture.width - 1;
    const th = texture.height - 1;
    for (let i = 0; i < steps; i++) {
      const t = i / steps;
      const u = (i + 1) / steps;
      const [a, b] = pt(t);
      const [c, d] = pt(u);
      const y0 = t * th;
      const y1 = u * th;
      drawTexturedTriangle(ctx, texture, a, b, c, [0, y0], [tw, y0], [0, y1]);
      drawTexturedTriangle(ctx, texture, b, d, c, [tw, y0], [tw, y1], [0, y1]);
    }
  }

  function drawRigPart(ctx, img, spec, target, rotDeg, scale, offsetX) {
    if (!img || !spec) return;
    const [x0, y0] = spec.bounds;
    const px = (spec.pivot[0] - x0) * scale;
    const py = (spec.pivot[1] - y0) * scale;
    const w = (img.naturalWidth || img.width) * scale;
    const h = (img.naturalHeight || img.height) * scale;
    ctx.save();
    ctx.translate(offsetX + target[0] * scale, target[1] * scale);
    if (Math.abs(rotDeg) > 0.005) ctx.rotate((rotDeg * Math.PI) / 180);
    ctx.drawImage(img, -px, -py, w, h);
    ctx.restore();
  }

  function drawAccessory(ctx, img, item, anchor, rotDeg, scale, offsetX) {
    if (!img || !item) return;
    const s = (item.scale || 1.0) * scale;
    const w = (img.naturalWidth || img.width) * s;
    const h = (img.naturalHeight || img.height) * s;
    const tx = anchor[0] + (item.x || 0);
    const ty = anchor[1] + (item.y || 0);
    ctx.save();
    ctx.translate(offsetX + tx * scale, ty * scale);
    if (Math.abs(rotDeg) > 0.005) ctx.rotate((rotDeg * Math.PI) / 180);
    ctx.drawImage(img, -w / 2, -h / 2, w, h);
    ctx.restore();
  }

  function drawClothingOverlay(ctx, img, meta, item, scale, offsetX) {
    if (!img || !meta || !item) return;
    const [x0, y0, x1, y1] = meta.bbox || [0, 0, 887, 1774];
    const cx = (x0 + x1) / 2 + (item.x || 0);
    const cy = (y0 + y1) / 2 + (item.y || 0);
    const w = (x1 - x0) * (item.scale || 1.0) * scale;
    const h = (y1 - y0) * (item.scale || 1.0) * scale;
    ctx.save();
    ctx.translate(offsetX + cx * scale, cy * scale);
    ctx.drawImage(img, -w / 2, -h / 2, w, h);
    ctx.restore();
  }

  // --- Compute Socket-Aligned Skeleton & Pose ---
  function computeAlignedRig(rigs) {
    const torsoRig = rigs.get(state.parts.body);
    if (!torsoRig) return null;
    const headRig = rigs.get(state.parts.head) || torsoRig;

    const tSock = torsoRig.sockets || {};
    const hSock = headRig.sockets || {};
    const J = {};
    const S = { ...tSock };

    // Neck / Head offset
    const tNeck = tSock.neck_socket || torsoRig.parts.head.pivot;
    const hNeck = hSock.neck_socket || headRig.parts.head.pivot;
    const hdx = tNeck[0] - hNeck[0];
    const hdy = tNeck[1] - hNeck[1];
    const headPivot = [headRig.parts.head.pivot[0] + hdx, headRig.parts.head.pivot[1] + hdy];
    if (hSock.head_top) S.head_top = [hSock.head_top[0] + hdx, hSock.head_top[1] + hdy];
    if (hSock.eyes) S.eyes = [hSock.eyes[0] + hdx, hSock.eyes[1] + hdy];

    // Arms per side (use sleeve/upper_arm rig for skeleton geometry)
    for (const side of ["left", "right"]) {
      const armRig = rigs.get(state.parts[side + "_sleeve"]) || rigs.get(state.parts[side + "_upper_arm"]) || torsoRig;
      const aSock = armRig.sockets || {};
      const tSh = tSock[side + "_shoulder_socket"] || torsoRig.joints[side + "_shoulder"];
      const aSh = aSock[side + "_shoulder_socket"] || armRig.joints[side + "_shoulder"];
      const adx = tSh[0] - aSh[0];
      const ady = tSh[1] - aSh[1];
      for (const jn of [side + "_shoulder", side + "_elbow", side + "_wrist"]) {
        J[jn] = [armRig.joints[jn][0] + adx, armRig.joints[jn][1] + ady];
      }
      S[side + "_hand_prop"] = [...J[side + "_wrist"]];
    }

    // Legs per side
    for (const side of ["left", "right"]) {
      const legRig = rigs.get(state.parts[side + "_thigh"]) || torsoRig;
      const lSock = legRig.sockets || {};
      const tHip = tSock[side + "_hip_socket"] || torsoRig.joints[side + "_hip"];
      const lHip = lSock[side + "_hip_socket"] || legRig.joints[side + "_hip"];
      const ldx = tHip[0] - lHip[0];
      const ldy = tHip[1] - lHip[1];
      for (const jn of [side + "_hip", side + "_knee", side + "_ankle"]) {
        J[jn] = [legRig.joints[jn][0] + ldx, legRig.joints[jn][1] + ldy];
      }
    }

    return { torsoRig, headRig, J, S, headPivot };
  }

  function computePose(J, animName, t) {
    const s = Math.sin(t * TAU);
    const lw0 = J.left_wrist, rw0 = J.right_wrist;
    const la0 = J.left_ankle, ra0 = J.right_ankle;
    const v = {
      left_wrist: [...lw0],
      right_wrist: [...rw0],
      left_ankle: [...la0],
      right_ankle: [...ra0],
      head_angle: 1.2 * s,
      head_variant: "neutral",
      left_projection: 1.0,
      right_projection: 1.0,
      right_elbow_override: null,
    };

    if (animName === "apose") {
      v.head_angle = 0;
    } else if (animName === "walk") {
      v.left_ankle = [la0[0] + 24 * s, la0[1] - 14 * Math.max(0, s)];
      v.right_ankle = [ra0[0] - 24 * s, ra0[1] - 14 * Math.max(0, -s)];
      v.left_wrist = [lw0[0] + 18 * s, lw0[1] - 6 * Math.abs(s)];
      v.right_wrist = [rw0[0] + 18 * s, rw0[1] - 6 * Math.abs(s)];
      v.head_angle = 1.2 * s;
    } else if (animName === "speaking") {
      const seq = [
        "neutral", "talk_a", "talk_e", "talk_m", "talk_o", "talk_ee",
        "talk_f", "neutral", "talk_u", "talk_l", "talk_s", "talk_a",
      ];
      v.head_variant = seq[Math.floor(t * seq.length * 3) % seq.length];
      v.head_angle = 2.0 * Math.sin(t * TAU * 2);
      v.right_wrist = [
        rw0[0] + 22 * Math.sin(t * TAU * 2),
        rw0[1] - 28 * Math.max(0, Math.sin(t * TAU * 2)),
      ];
    } else if (animName === "wave") {
      const q = windowFn(t, 0.03, 0.28, 0.72, 0.97);
      const sh = J.right_shoulder, restEl = J.right_elbow, restWr = J.right_wrist;
      const a = (mix(angleDeg(sh, restEl), 38.0, q) * Math.PI) / 180;
      const b = ((mix(angleDeg(restEl, restWr), 252.0, q) + 9.0 * Math.sin(t * TAU * 4) * q) * Math.PI) / 180;
      const l1 = dist(sh, restEl);
      const l2 = dist(restEl, restWr);
      const mid = [sh[0] + l1 * Math.cos(a), sh[1] + l1 * Math.sin(a)];
      v.right_elbow_override = mid;
      v.right_wrist = [mid[0] + l2 * Math.cos(b), mid[1] + l2 * Math.sin(b)];
      v.head_angle = 1.5 * s;
    } else if (animName === "typing") {
      const left = Math.sin(t * TAU * 4);
      const right = Math.sin(t * TAU * 4 + Math.PI * 0.7);
      v.left_wrist = [355.0 + 9.0 * left, 845.0 + 4.0 * left];
      v.right_wrist = [530.0 + 9.0 * right, 845.0 + 4.0 * right];
      v.head_angle = 0.6 * s;
      v.left_projection = 0.88;
      v.right_projection = 0.88;
    } else {
      // idle
      v.head_angle = 1.2 * s;
      if (t > 0.48 && t < 0.52) v.head_variant = "blink";
    }

    if (state.expr !== "auto") {
      v.head_variant = state.expr;
    }
    return v;
  }

  function renderFrameToCanvas(canvas, t) {
    if (!activeResources) return;
    const { rigs, slotImgs, accImgs, clImgs } = activeResources;
    const aligned = computeAlignedRig(rigs);
    if (!aligned) return;

    const { torsoRig, headRig, J, S, headPivot } = aligned;
    const ctx = canvas.getContext("2d");
    const cw = canvas.width;
    const ch = canvas.height;
    ctx.clearRect(0, 0, cw, ch);

    const rigW = torsoRig.canvas[0] || 887;
    const rigH = torsoRig.canvas[1] || 1774;
    const scale = ch / rigH;
    const offsetX = (cw - rigW * scale) / 2;

    const pose = computePose(J, state.anim, t);
    const isTyping = state.anim === "typing";

    // 1. Back accessories
    if (state.accessories.back && accImgs.back) {
      const anchor = S.back || torsoRig.parts.body.pivot;
      drawAccessory(ctx, accImgs.back, state.accessories.back, anchor, 0, scale, offsetX);
    }

    // 2. Typing desk legs (behind legs)
    if (isTyping) {
      ctx.save();
      ctx.fillStyle = "#533123";
      ctx.strokeStyle = "#915f3d";
      ctx.lineWidth = Math.max(1, 3 * scale);
      for (const lx of [78, 778]) {
        ctx.beginPath();
        ctx.roundRect(offsetX + lx * scale, 1040 * scale, 26 * scale, 695 * scale, 5 * scale);
        ctx.fill();
        ctx.stroke();
      }
      ctx.restore();
    }

    // 3. Legs (left & right)
    for (const [side, branch] of [["left", 1], ["right", -1]]) {
      const hip = J[side + "_hip"], knee = J[side + "_knee"], ankle = J[side + "_ankle"];
      const target = pose[side + "_ankle"];
      const [mid, tip] = solveIK(hip, knee, ankle, target, branch, 1.0);
      const da = angleDeg(hip, mid) - angleDeg(hip, knee);
      const db = angleDeg(mid, tip) - angleDeg(knee, ankle);

      const thighRig = rigs.get(state.parts[side + "_thigh"]) || torsoRig;
      const shinRig = rigs.get(state.parts[side + "_shin"]) || torsoRig;
      const footRig = rigs.get(state.parts[side + "_foot"]) || torsoRig;

      drawRigPart(ctx, slotImgs[side + "_thigh"], thighRig.parts[side + "_thigh"], hip, da, scale, offsetX);
      drawRigPart(ctx, slotImgs[side + "_shin"], shinRig.parts[side + "_shin"], mid, db, scale, offsetX);
      drawRigPart(ctx, slotImgs[side + "_foot"], footRig.parts[side + "_foot"], tip, 0, scale, offsetX);
    }

    // 4. Torso / Body
    drawRigPart(ctx, slotImgs.body, torsoRig.parts.body, torsoRig.parts.body.pivot, 0, scale, offsetX);

    // 5. Clothing overlays (bottom -> shoes -> top -> outfit)
    for (const cslot of ["shoes", "bottom", "top", "outfit"]) {
      const citem = state.clothing[cslot];
      if (citem && clImgs[cslot]) {
        drawClothingOverlay(ctx, clImgs[cslot], clById.get(citem.id), citem, scale, offsetX);
      }
    }

    // 6. Neck accessories
    if (state.accessories.neck_acc && accImgs.neck_acc) {
      const anchor = S.neck_acc || headPivot;
      drawAccessory(ctx, accImgs.neck_acc, state.accessories.neck_acc, anchor, 0, scale, offsetX);
    }

    // 7. Head + viseme delta
    const headCid = state.parts.head;
    const cachedHead = headCompositeCache.get(headCid + "::" + pose.head_variant) || slotImgs.head;
    if (!headCompositeCache.has(headCid + "::" + pose.head_variant)) {
      getHeadCanvas(headCid, headRig, pose.head_variant);
    }
    drawRigPart(ctx, cachedHead, headRig.parts.head, headPivot, pose.head_angle, scale, offsetX);

    // 8. Head accessories (eyes, head_top) rotating around head pivot
    for (const sock of ["eyes", "head_top"]) {
      if (state.accessories[sock] && accImgs[sock]) {
        const basePt = S[sock] || headPivot;
        const rotRel = vrot([basePt[0] - headPivot[0], basePt[1] - headPivot[1]], pose.head_angle);
        const anchor = [headPivot[0] + rotRel[0], headPivot[1] + rotRel[1]];
        drawAccessory(ctx, accImgs[sock], state.accessories[sock], anchor, pose.head_angle, scale, offsetX);
      }
    }

    // 9. Typing desk top + keyboard
    if (isTyping) {
      ctx.save();
      ctx.fillStyle = "#5d3523";
      ctx.strokeStyle = "#e6b47b";
      ctx.lineWidth = Math.max(1, 4 * scale);
      ctx.beginPath();
      ctx.roundRect(offsetX + 55 * scale, 960 * scale, 775 * scale, 92 * scale, 12 * scale);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#a36a40";
      ctx.fillRect(offsetX + 55 * scale, 952 * scale, 775 * scale, 26 * scale);
      if (sharedKeyboardImg) {
        ctx.drawImage(sharedKeyboardImg, offsetX + 230 * scale, 865 * scale, 430 * scale, 145 * scale);
      }
      ctx.restore();
    }

    // 10. Arms (Bezier sleeve OR granular upper/forearm segments + hand + shoulder cap)
    const wrists = {};
    for (const side of ["left", "right"]) {
      const sh = J[side + "_shoulder"], el = J[side + "_elbow"], wr = J[side + "_wrist"];
      const branch = side === "right" && isTyping ? -1 : 1;
      const proj = pose[side + "_projection"];
      let mid, tip;
      if (side === "right" && pose.right_elbow_override) {
        mid = pose.right_elbow_override;
        tip = pose.right_wrist;
      } else {
        [mid, tip] = solveIK(sh, el, wr, pose[side + "_wrist"], branch, proj);
      }
      wrists[side] = tip;
      const da = angleDeg(sh, mid) - angleDeg(sh, el);
      const db = angleDeg(mid, tip) - angleDeg(el, wr);

      const sleeveCid = state.parts[side + "_sleeve"];
      const upperCid = state.parts[side + "_upper_arm"];
      const foreCid = state.parts[side + "_forearm"];
      const handCid = state.parts[side + "_hand"];
      const capCid = state.parts[side + "_shoulder_cap"];

      const useSegmentedArm = upperCid !== sleeveCid || foreCid !== sleeveCid;
      if (useSegmentedArm) {
        const uRig = rigs.get(upperCid) || torsoRig;
        const fRig = rigs.get(foreCid) || torsoRig;
        drawRigPart(ctx, slotImgs[side + "_upper_arm"], uRig.parts[side + "_upper_arm"], sh, da, scale, offsetX);
        drawRigPart(ctx, slotImgs[side + "_forearm"], fRig.parts[side + "_forearm"], mid, db, scale, offsetX);
      } else {
        const sRig = rigs.get(sleeveCid) || torsoRig;
        drawDeformedArm(ctx, slotImgs[side + "_sleeve"], sRig, sh, mid, tip, scale, offsetX);
      }

      if (isTyping && sharedTypingHandImg) {
        ctx.save();
        const hx = offsetX + (tip[0] - 45) * scale;
        const hy = (tip[1] - 5) * scale;
        const hw = 90 * scale, hh = 125 * scale;
        if (side === "left") {
          ctx.translate(hx + hw, hy);
          ctx.scale(-1, 1);
          ctx.drawImage(sharedTypingHandImg, 0, 0, hw, hh);
        } else {
          ctx.drawImage(sharedTypingHandImg, hx, hy, hw, hh);
        }
        ctx.restore();
      } else {
        const hRig = rigs.get(handCid) || torsoRig;
        drawRigPart(ctx, slotImgs[side + "_hand"], hRig.parts[side + "_hand"], tip, db * 0.6, scale, offsetX);
      }

      const cRig = rigs.get(capCid) || torsoRig;
      drawRigPart(ctx, slotImgs[side + "_shoulder_cap"], cRig.parts[side + "_shoulder_cap"], sh, 0, scale, offsetX);
    }

    // 11. Hand props
    if (state.accessories.left_hand_prop && accImgs.left_hand_prop && wrists.left) {
      drawAccessory(ctx, accImgs.left_hand_prop, state.accessories.left_hand_prop, wrists.left, 0, scale, offsetX);
    }
    if (state.accessories.right_hand_prop && accImgs.right_hand_prop && wrists.right) {
      drawAccessory(ctx, accImgs.right_hand_prop, state.accessories.right_hand_prop, wrists.right, 0, scale, offsetX);
    }
  }

  function animate(now) {
    const dt = Math.min(0.1, (now - lastFrameMs) / 1000);
    lastFrameMs = now;
    if (state.playing && state.anim !== "apose") {
      const dur = ANIM_DURATIONS[state.anim] || 2.5;
      animTime = (animTime + (dt * state.speed) / dur) % 1.0;
    }
    const canvas = document.getElementById("puppet-canvas");
    if (canvas) renderFrameToCanvas(canvas, state.anim === "apose" ? 0 : animTime);
    requestAnimationFrame(animate);
  }

  // --- Actions & Character Manipulation ---
  function applyCharacterToUnlocked(charId) {
    for (const s of SLOTS) {
      if (!state.locks[s.key]) {
        state.parts[s.key] = charId;
      }
    }
    renderPartsInspector();
    highlightSelectedCard();
    syncActiveResources();
  }

  function setSlotCharacter(slotKey, charId) {
    state.parts[slotKey] = charId;
    if (state.symmetry) {
      const def = SLOTS.find((s) => s.key === slotKey);
      if (def && def.mirror && !state.locks[def.mirror]) {
        state.parts[def.mirror] = charId;
      }
    }
    renderPartsInspector();
    syncActiveResources();
  }

  function pickRandomChar(pool) {
    const list = pool && pool.length ? pool : catalog.characters;
    return list[Math.floor(Math.random() * list.length)].id;
  }

  function randomizeUnlockedParts() {
    const pool = filteredChars.length >= 2 ? filteredChars : catalog.characters;
    const handled = new Set();
    for (const s of SLOTS) {
      if (state.locks[s.key] || handled.has(s.key)) continue;
      const cid = pickRandomChar(pool);
      state.parts[s.key] = cid;
      handled.add(s.key);
      if (state.symmetry && s.mirror && !state.locks[s.mirror]) {
        state.parts[s.mirror] = cid;
        handled.add(s.mirror);
      }
    }
    renderPartsInspector();
    highlightSelectedCard();
    syncActiveResources();
    showToast("🎲 Randomized unlocked body parts!");
  }

  function randomizeFullCharacter() {
    const pool = filteredChars.length >= 1 ? filteredChars : catalog.characters;
    const cid = pickRandomChar(pool);
    applyCharacterToUnlocked(cid);
    const meta = charById.get(cid);
    showToast("🎲 Loaded " + (meta ? meta.name : cid));
  }

  function randomizeAccessories() {
    for (const slot of ACC_SLOTS) {
      const cur = state.accessories[slot.key];
      if (cur && cur.locked) continue;
      // ~60% chance to equip each unlocked slot, or clear it
      if (Math.random() < 0.65) {
        const candidates = catalog.accessories.filter((a) => a.slot === slot.key);
        if (candidates.length) {
          const pick = candidates[Math.floor(Math.random() * candidates.length)];
          state.accessories[slot.key] = { id: pick.id, x: 0, y: 0, scale: slot.defaultScale, locked: false };
        }
      } else {
        delete state.accessories[slot.key];
      }
    }
    renderAccessoriesTab();
    syncActiveResources();
    showToast("🎲 Randomized unlocked accessories!");
  }

  function randomizeClothing() {
    for (const slot of CL_SLOTS) {
      const cur = state.clothing[slot.key];
      if (cur && cur.locked) continue;
      delete state.clothing[slot.key];
    }
    const useFullOutfit = Math.random() < 0.45;
    if (useFullOutfit && !(state.clothing.outfit && state.clothing.outfit.locked)) {
      const opts = catalog.clothing.filter((c) => c.slot === "outfit");
      if (opts.length) {
        const pick = opts[Math.floor(Math.random() * opts.length)];
        state.clothing.outfit = { id: pick.id, x: 0, y: 0, scale: 1.0, locked: false };
      }
    } else {
      for (const s of ["top", "bottom", "shoes"]) {
        if (state.clothing[s] && state.clothing[s].locked) continue;
        const opts = catalog.clothing.filter((c) => c.slot === s);
        if (opts.length) {
          const pick = opts[Math.floor(Math.random() * opts.length)];
          state.clothing[s] = { id: pick.id, x: 0, y: 0, scale: 1.0, locked: false };
        }
      }
    }
    renderClothingTab();
    syncActiveResources();
    showToast("🎲 Randomized unlocked clothing!");
  }

  // --- URL Share State ---
  function encodeShareHash() {
    // Compact representation: if most slots match body, only encode overrides
    const base = state.parts.body;
    const overrides = {};
    for (const s of SLOTS) {
      if (state.parts[s.key] !== base) overrides[s.key] = state.parts[s.key];
    }
    const locked = Object.keys(state.locks).filter((k) => state.locks[k]);
    const payload = {
      b: base,
      o: overrides,
      l: locked,
      a: state.accessories,
      c: state.clothing,
      an: state.anim,
      ex: state.expr,
    };
    const json = JSON.stringify(payload);
    return "#s=" + btoa(unescape(encodeURIComponent(json)));
  }

  function tryLoadFromHash() {
    const hash = window.location.hash || "";
    if (!hash.startsWith("#s=")) return false;
    try {
      const json = decodeURIComponent(escape(atob(hash.slice(3))));
      const p = JSON.parse(json);
      if (!p.b || !charById.has(p.b)) return false;
      for (const s of SLOTS) {
        const cid = (p.o && p.o[s.key]) || p.b;
        state.parts[s.key] = charById.has(cid) ? cid : p.b;
        state.locks[s.key] = Array.isArray(p.l) && p.l.includes(s.key);
      }
      state.accessories = p.a && typeof p.a === "object" ? p.a : {};
      state.clothing = p.c && typeof p.c === "object" ? p.c : {};
      if (p.an && ANIM_DURATIONS[p.an]) state.anim = p.an;
      if (p.ex) state.expr = p.ex;
      return true;
    } catch {
      return false;
    }
  }

  // --- Copy kitbash.py CLI ---
  function buildKitbashCli() {
    const p = state.parts;
    const base = "assets/riggable_puppet/characters/";
    const cmd = [
      "python3 assets/_rig_shared/kitbash.py",
      "  --torso " + base + p.body,
      "  --head " + base + p.head,
      "  --arms " + base + p.left_sleeve,
      "  --legs " + base + p.left_thigh,
      "  --shoes " + base + p.left_foot,
      "  --out ./custom_rig",
    ].join(" \\\n");
    return cmd;
  }

  // --- Export PNG ---
  function exportTransparentPng() {
    const off = document.createElement("canvas");
    off.width = 887;
    off.height = 1774;
    renderFrameToCanvas(off, state.anim === "apose" ? 0 : animTime);
    const link = document.createElement("a");
    link.download = "assetrizz-" + (state.parts.body || "character") + "-" + state.anim + ".png";
    link.href = off.toDataURL("image/png");
    link.click();
    showToast("📸 Exported 887×1774 transparent PNG!");
  }

  // --- UI Rendering ---
  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 2400);
  }

  function updateActiveChip() {
    const chip = document.getElementById("active-character-chip");
    if (!chip) return;
    const uniqueIds = new Set(Object.values(state.parts));
    const torso = charById.get(state.parts.body);
    const accCount = Object.keys(state.accessories).length;
    const clCount = Object.keys(state.clothing).length;
    if (uniqueIds.size === 1 && torso) {
      chip.textContent = torso.name + " · " + torso.body_type + (accCount ? " · " + accCount + " acc" : "") + (clCount ? " · " + clCount + " clothing" : "");
    } else {
      chip.textContent = "Custom Kitbash (" + uniqueIds.size + " source chars)" + (accCount ? " · " + accCount + " acc" : "") + (clCount ? " · " + clCount + " clothing" : "");
    }
  }

  function filterCharacters() {
    const q = charSearchTerm.trim().toLowerCase();
    const tokens = q ? q.split(/\s+/) : [];
    filteredChars = catalog.characters.filter((c) => {
      if (activeGroupFilter !== "all" && c.group !== activeGroupFilter) return false;
      if (activeBodyFilter !== "all" && c.body_type !== activeBodyFilter) return false;
      if (tokens.length) {
        const hay = (c.id + " " + c.name + " " + (c.full_name || "") + " " + c.group + " " + c.body_type + " " + c.theme + " " + (c.tags || []).join(" ")).toLowerCase();
        for (const tok of tokens) {
          if (!hay.includes(tok)) return false;
        }
      }
      return true;
    });
    galleryLimit = 60;
    renderGalleryGrid();
  }

  function renderGalleryGrid() {
    const grid = document.getElementById("char-grid");
    const countEl = document.getElementById("gallery-count");
    const footer = document.getElementById("gallery-footer");
    const btnMore = document.getElementById("btn-load-more");
    if (!grid) return;

    countEl.textContent = filteredChars.length.toLocaleString();
    const slice = filteredChars.slice(0, galleryLimit);
    const frag = document.createDocumentFragment();
    for (const c of slice) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "char-card" + (state.parts.body === c.id ? " selected" : "");
      card.dataset.id = c.id;
      card.title = c.full_name || c.name;
      card.innerHTML =
        '<img loading="lazy" decoding="async" src="assets/characters/' + encodeURIComponent(c.id) + '/thumb.webp" alt="" />' +
        '<div class="char-name"></div>' +
        '<div class="char-meta"></div>';
      card.querySelector(".char-name").textContent = c.name;
      card.querySelector(".char-meta").textContent = c.body_type + " · " + c.group;
      card.addEventListener("click", () => {
        applyCharacterToUnlocked(c.id);
        document.getElementById("gallery-panel").classList.remove("open");
      });
      frag.appendChild(card);
    }
    grid.innerHTML = "";
    grid.appendChild(frag);

    if (filteredChars.length > galleryLimit) {
      footer.classList.remove("hidden");
      btnMore.textContent = "Load more (" + slice.length + " / " + filteredChars.length + ")";
    } else {
      footer.classList.add("hidden");
    }
  }

  function highlightSelectedCard() {
    document.querySelectorAll(".char-card.selected").forEach((el) => el.classList.remove("selected"));
    const el = document.querySelector('.char-card[data-id="' + CSS.escape(state.parts.body || "") + '"]');
    if (el) el.classList.add("selected");
  }

  function renderPartsInspector() {
    const list = document.getElementById("parts-list");
    if (!list) return;
    const frag = document.createDocumentFragment();
    for (const s of SLOTS) {
      const cid = state.parts[s.key];
      const meta = charById.get(cid);
      const locked = !!state.locks[s.key];
      const row = document.createElement("div");
      row.className = "slot-row" + (locked ? " locked" : "");
      row.innerHTML =
        '<div class="slot-info">' +
          '<img class="slot-thumb" loading="lazy" src="assets/characters/' + encodeURIComponent(cid) + '/thumb.webp" alt="" />' +
          '<div class="slot-text">' +
            '<div class="slot-label"></div>' +
            '<div class="slot-source"></div>' +
          '</div>' +
        '</div>' +
        '<div class="slot-actions">' +
          '<button type="button" class="slot-btn btn-lock' + (locked ? " locked" : "") + '" title="Lock/Unlock slot">' + (locked ? "🔒" : "🔓") + '</button>' +
          '<button type="button" class="slot-btn btn-roll" title="Roll random character for this part">🎲</button>' +
          '<button type="button" class="slot-btn btn-pick" title="Pick any character for this part">Pick</button>' +
        '</div>';
      row.querySelector(".slot-label").textContent = s.label;
      row.querySelector(".slot-source").textContent = meta ? meta.name : cid;

      row.querySelector(".btn-lock").addEventListener("click", () => {
        const next = !state.locks[s.key];
        state.locks[s.key] = next;
        if (state.symmetry && s.mirror) state.locks[s.mirror] = next;
        renderPartsInspector();
      });

      row.querySelector(".btn-roll").addEventListener("click", () => {
        const pool = filteredChars.length >= 2 ? filteredChars : catalog.characters;
        const nextCid = pickRandomChar(pool);
        setSlotCharacter(s.key, nextCid);
      });

      row.querySelector(".btn-pick").addEventListener("click", () => {
        openPartPicker(s);
      });

      frag.appendChild(row);
    }
    list.innerHTML = "";
    list.appendChild(frag);
  }

  function renderAccessoriesTab() {
    const badge = document.getElementById("acc-count-badge");
    const eqWrap = document.getElementById("equipped-acc");
    const grid = document.getElementById("acc-grid");
    const q = (document.getElementById("acc-search").value || "").trim().toLowerCase();
    const slotFilter = document.getElementById("acc-slot-filter").value;

    const eqEntries = Object.entries(state.accessories);
    badge.textContent = eqEntries.length;

    // Equipped controls with X/Y/Scale + Lock
    eqWrap.innerHTML = "";
    for (const [slot, item] of eqEntries) {
      const meta = accById.get(item.id);
      if (!meta) continue;
      const card = document.createElement("div");
      card.className = "equipped-card" + (item.locked ? " locked" : "");
      card.innerHTML =
        '<div class="equipped-head">' +
          '<span class="equipped-title"></span>' +
          '<div class="slot-actions">' +
            '<button type="button" class="slot-btn btn-lock' + (item.locked ? " locked" : "") + '">' + (item.locked ? "🔒" : "🔓") + '</button>' +
            '<button type="button" class="slot-btn btn-rm" title="Remove">✕</button>' +
          '</div>' +
        '</div>' +
        '<div class="equipped-sliders">' +
          '<label>X <input type="range" class="sl-x" min="-160" max="160" step="2" value="' + (item.x || 0) + '" /></label>' +
          '<label>Y <input type="range" class="sl-y" min="-160" max="160" step="2" value="' + (item.y || 0) + '" /></label>' +
          '<label>Scale <input type="range" class="sl-s" min="0.3" max="1.8" step="0.05" value="' + (item.scale || 1.0) + '" /></label>' +
        '</div>';
      card.querySelector(".equipped-title").textContent = meta.name + " (" + slot.replace(/_/g, " ") + ")";
      card.querySelector(".btn-lock").addEventListener("click", () => {
        item.locked = !item.locked;
        renderAccessoriesTab();
      });
      card.querySelector(".btn-rm").addEventListener("click", () => {
        delete state.accessories[slot];
        renderAccessoriesTab();
        syncActiveResources();
      });
      card.querySelector(".sl-x").addEventListener("input", (e) => { item.x = Number(e.target.value); });
      card.querySelector(".sl-y").addEventListener("input", (e) => { item.y = Number(e.target.value); });
      card.querySelector(".sl-s").addEventListener("input", (e) => { item.scale = Number(e.target.value); });
      eqWrap.appendChild(card);
    }

    // Filtered grid
    const list = catalog.accessories.filter((a) => {
      if (slotFilter !== "all" && a.slot !== slotFilter) return false;
      if (q && !(a.name.toLowerCase().includes(q) || a.id.toLowerCase().includes(q) || a.tags.join(" ").includes(q))) return false;
      return true;
    });

    const frag = document.createDocumentFragment();
    for (const a of list.slice(0, 180)) {
      const isEq = state.accessories[a.slot] && state.accessories[a.slot].id === a.id;
      const card = document.createElement("button");
      card.type = "button";
      card.className = "item-card" + (isEq ? " equipped" : "");
      card.innerHTML =
        '<img loading="lazy" decoding="async" src="' + a.path + '" alt="" />' +
        '<div class="item-name"></div>' +
        '<div class="item-slot"></div>';
      card.querySelector(".item-name").textContent = a.name;
      card.querySelector(".item-slot").textContent = a.slot.replace(/_/g, " ");
      card.addEventListener("click", () => {
        if (isEq) {
          delete state.accessories[a.slot];
        } else {
          const def = ACC_SLOTS.find((s) => s.key === a.slot);
          state.accessories[a.slot] = { id: a.id, x: 0, y: 0, scale: def ? def.defaultScale : 0.85, locked: false };
        }
        renderAccessoriesTab();
        syncActiveResources();
      });
      frag.appendChild(card);
    }
    grid.innerHTML = "";
    grid.appendChild(frag);
  }

  function renderClothingTab() {
    const badge = document.getElementById("cl-count-badge");
    const eqWrap = document.getElementById("equipped-cl");
    const grid = document.getElementById("cl-grid");
    const q = (document.getElementById("cl-search").value || "").trim().toLowerCase();
    const slotFilter = document.getElementById("cl-slot-filter").value;

    const eqEntries = Object.entries(state.clothing);
    badge.textContent = eqEntries.length;

    eqWrap.innerHTML = "";
    for (const [slot, item] of eqEntries) {
      const meta = clById.get(item.id);
      if (!meta) continue;
      const card = document.createElement("div");
      card.className = "equipped-card" + (item.locked ? " locked" : "");
      card.innerHTML =
        '<div class="equipped-head">' +
          '<span class="equipped-title"></span>' +
          '<div class="slot-actions">' +
            '<button type="button" class="slot-btn btn-lock' + (item.locked ? " locked" : "") + '">' + (item.locked ? "🔒" : "🔓") + '</button>' +
            '<button type="button" class="slot-btn btn-rm" title="Remove">✕</button>' +
          '</div>' +
        '</div>' +
        '<div class="equipped-sliders">' +
          '<label>X <input type="range" class="sl-x" min="-120" max="120" step="2" value="' + (item.x || 0) + '" /></label>' +
          '<label>Y <input type="range" class="sl-y" min="-120" max="120" step="2" value="' + (item.y || 0) + '" /></label>' +
          '<label>Scale <input type="range" class="sl-s" min="0.6" max="1.5" step="0.02" value="' + (item.scale || 1.0) + '" /></label>' +
        '</div>';
      card.querySelector(".equipped-title").textContent = meta.name + " (" + slot + ")";
      card.querySelector(".btn-lock").addEventListener("click", () => {
        item.locked = !item.locked;
        renderClothingTab();
      });
      card.querySelector(".btn-rm").addEventListener("click", () => {
        delete state.clothing[slot];
        renderClothingTab();
        syncActiveResources();
      });
      card.querySelector(".sl-x").addEventListener("input", (e) => { item.x = Number(e.target.value); });
      card.querySelector(".sl-y").addEventListener("input", (e) => { item.y = Number(e.target.value); });
      card.querySelector(".sl-s").addEventListener("input", (e) => { item.scale = Number(e.target.value); });
      eqWrap.appendChild(card);
    }

    const list = catalog.clothing.filter((c) => {
      if (slotFilter !== "all" && c.slot !== slotFilter) return false;
      if (q && !(c.name.toLowerCase().includes(q) || c.id.toLowerCase().includes(q) || c.tags.join(" ").includes(q))) return false;
      return true;
    });

    const frag = document.createDocumentFragment();
    for (const c of list.slice(0, 180)) {
      const isEq = state.clothing[c.slot] && state.clothing[c.slot].id === c.id;
      const card = document.createElement("button");
      card.type = "button";
      card.className = "item-card" + (isEq ? " equipped" : "");
      card.innerHTML =
        '<img loading="lazy" decoding="async" src="' + c.path + '" alt="" />' +
        '<div class="item-name"></div>' +
        '<div class="item-slot"></div>';
      card.querySelector(".item-name").textContent = c.name;
      card.querySelector(".item-slot").textContent = c.slot + " · " + c.body_type;
      card.addEventListener("click", () => {
        if (isEq) {
          delete state.clothing[c.slot];
        } else {
          state.clothing[c.slot] = { id: c.id, x: 0, y: 0, scale: 1.0, locked: false };
        }
        renderClothingTab();
        syncActiveResources();
      });
      frag.appendChild(card);
    }
    grid.innerHTML = "";
    grid.appendChild(frag);
  }

  // --- Part Picker Modal ---
  function openPartPicker(slotDef) {
    pickerTargetSlot = slotDef;
    document.getElementById("picker-title").textContent = "Pick Character for " + slotDef.label;
    const input = document.getElementById("picker-search");
    input.value = "";
    renderPickerGrid("");
    document.getElementById("picker-modal").classList.remove("hidden");
    input.focus();
  }

  function renderPickerGrid(query) {
    const grid = document.getElementById("picker-grid");
    const q = query.trim().toLowerCase();
    const list = catalog.characters.filter((c) => {
      if (!q) return true;
      const hay = (c.id + " " + c.name + " " + c.group + " " + c.body_type + " " + c.theme + " " + (c.tags || []).join(" ")).toLowerCase();
      return hay.includes(q);
    });
    const frag = document.createDocumentFragment();
    for (const c of list.slice(0, 120)) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "char-card";
      card.innerHTML =
        '<img loading="lazy" decoding="async" src="assets/characters/' + encodeURIComponent(c.id) + '/thumb.webp" alt="" />' +
        '<div class="char-name"></div>' +
        '<div class="char-meta"></div>';
      card.querySelector(".char-name").textContent = c.name;
      card.querySelector(".char-meta").textContent = c.body_type + " · " + c.group;
      card.addEventListener("click", () => {
        if (pickerTargetSlot) setSlotCharacter(pickerTargetSlot.key, c.id);
        document.getElementById("picker-modal").classList.add("hidden");
      });
      frag.appendChild(card);
    }
    grid.innerHTML = "";
    grid.appendChild(frag);
  }

  // --- Wire Events & Boot ---
  function bindEvents() {
    let searchDebounce = null;
    document.getElementById("char-search").addEventListener("input", (e) => {
      charSearchTerm = e.target.value;
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(filterCharacters, 120);
    });

    document.querySelectorAll("#category-pills .pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#category-pills .pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeGroupFilter = btn.dataset.group;
        filterCharacters();
      });
    });

    document.getElementById("body-type-filter").addEventListener("change", (e) => {
      activeBodyFilter = e.target.value;
      filterCharacters();
    });

    document.getElementById("btn-load-more").addEventListener("click", () => {
      galleryLimit += 60;
      renderGalleryGrid();
    });

    // Top action bar
    document.getElementById("btn-random-parts").addEventListener("click", randomizeUnlockedParts);
    document.getElementById("btn-random-char").addEventListener("click", randomizeFullCharacter);
    document.getElementById("btn-random-acc").addEventListener("click", randomizeAccessories);

    document.getElementById("btn-unlock-all").addEventListener("click", () => {
      for (const s of SLOTS) state.locks[s.key] = false;
      renderPartsInspector();
      showToast("🔓 Unlocked all body parts");
    });
    document.getElementById("btn-lock-all").addEventListener("click", () => {
      for (const s of SLOTS) state.locks[s.key] = true;
      renderPartsInspector();
      showToast("🔒 Locked all body parts");
    });

    document.getElementById("btn-export-png").addEventListener("click", exportTransparentPng);

    document.getElementById("btn-copy-cli").addEventListener("click", async () => {
      const cli = buildKitbashCli();
      try {
        await navigator.clipboard.writeText(cli);
        showToast("📋 Copied kitbash.py CLI command!");
      } catch {
        window.prompt("Copy kitbash.py CLI command:", cli);
      }
    });

    document.getElementById("btn-share").addEventListener("click", async () => {
      const hash = encodeShareHash();
      window.history.replaceState(null, "", hash);
      const url = window.location.href;
      try {
        await navigator.clipboard.writeText(url);
        showToast("🔗 Share link copied to clipboard!");
      } catch {
        showToast("🔗 Share link updated in URL bar!");
      }
    });

    // Animation & Expression & Stage controls
    document.querySelectorAll("#anim-pills .pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#anim-pills .pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.anim = btn.dataset.anim;
        animTime = 0;
      });
    });

    document.querySelectorAll("#expr-pills .pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#expr-pills .pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.expr = btn.dataset.expr;
      });
    });

    const btnPlay = document.getElementById("btn-play-pause");
    btnPlay.addEventListener("click", () => {
      state.playing = !state.playing;
      btnPlay.textContent = state.playing ? "⏸ Pause" : "▶ Play";
    });

    const speedSlider = document.getElementById("speed-slider");
    const speedVal = document.getElementById("speed-val");
    speedSlider.addEventListener("input", () => {
      state.speed = Number(speedSlider.value);
      speedVal.textContent = state.speed.toFixed(2).replace(/0$/, "") + "×";
    });

    document.getElementById("bg-select").addEventListener("change", (e) => {
      const wrap = document.getElementById("stage-wrap");
      wrap.classList.remove("bg-grid", "bg-light", "bg-checker", "bg-chroma");
      wrap.classList.add(e.target.value);
    });

    // Inspector tabs
    document.querySelectorAll(".tabs .tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".tabs .tab").forEach((t) => t.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById("tab-" + tab.dataset.tab).classList.add("active");
      });
    });

    document.getElementById("chk-symmetry").addEventListener("change", (e) => {
      state.symmetry = e.target.checked;
    });

    const toggleGroupLock = (groupName) => {
      const groupSlots = SLOTS.filter((s) => s.group === groupName);
      const allLocked = groupSlots.every((s) => state.locks[s.key]);
      for (const s of groupSlots) state.locks[s.key] = !allLocked;
      renderPartsInspector();
    };
    document.getElementById("btn-lock-arms").addEventListener("click", () => toggleGroupLock("arms"));
    document.getElementById("btn-lock-legs").addEventListener("click", () => toggleGroupLock("legs"));
    document.getElementById("btn-lock-upper").addEventListener("click", () => toggleGroupLock("upper"));

    // Accessories & clothing tab controls
    document.getElementById("acc-search").addEventListener("input", renderAccessoriesTab);
    document.getElementById("acc-slot-filter").addEventListener("change", renderAccessoriesTab);
    document.getElementById("btn-rand-acc-tab").addEventListener("click", randomizeAccessories);
    document.getElementById("btn-clear-acc").addEventListener("click", () => {
      for (const [k, v] of Object.entries(state.accessories)) {
        if (!v.locked) delete state.accessories[k];
      }
      renderAccessoriesTab();
      syncActiveResources();
    });

    document.getElementById("cl-search").addEventListener("input", renderClothingTab);
    document.getElementById("cl-slot-filter").addEventListener("change", renderClothingTab);
    document.getElementById("btn-rand-cl-tab").addEventListener("click", randomizeClothing);
    document.getElementById("btn-clear-cl").addEventListener("click", () => {
      for (const [k, v] of Object.entries(state.clothing)) {
        if (!v.locked) delete state.clothing[k];
      }
      renderClothingTab();
      syncActiveResources();
    });

    // Picker modal
    document.getElementById("btn-close-picker").addEventListener("click", () => {
      document.getElementById("picker-modal").classList.add("hidden");
    });
    document.querySelector("#picker-modal .modal-backdrop").addEventListener("click", () => {
      document.getElementById("picker-modal").classList.add("hidden");
    });
    document.getElementById("picker-search").addEventListener("input", (e) => {
      renderPickerGrid(e.target.value);
    });

    // Mobile drawers
    document.getElementById("btn-mobile-gallery").addEventListener("click", () => {
      document.getElementById("gallery-panel").classList.toggle("open");
      document.getElementById("inspector-panel").classList.remove("open");
    });
    document.getElementById("btn-mobile-inspector").addEventListener("click", () => {
      document.getElementById("inspector-panel").classList.toggle("open");
      document.getElementById("gallery-panel").classList.remove("open");
    });
  }

  async function init() {
    bindEvents();
    const [catRes, kbImg, thImg] = await Promise.all([
      fetch("data/catalog.json").then((r) => r.json()),
      loadImage("assets/shared/props/keyboard.webp"),
      loadImage("assets/shared/parts/typing-hand-master.webp"),
    ]);
    catalog = catRes;
    sharedKeyboardImg = kbImg;
    sharedTypingHandImg = thImg;

    for (const c of catalog.characters) charById.set(c.id, c);
    for (const a of catalog.accessories) accById.set(a.id, a);
    for (const cl of catalog.clothing) clById.set(cl.id, cl);

    const st = catalog.stats;
    document.getElementById("stats-bar").textContent =
      st.characters.toLocaleString() + " characters · " +
      st.accessories.toLocaleString() + " accessories · " +
      st.clothing.toLocaleString() + " clothing · " +
      st.animations + " animations";

    if (!tryLoadFromHash()) {
      const initial = catalog.characters.find((c) => c.id.startsWith("rigchar_")) || catalog.characters[0];
      for (const s of SLOTS) {
        state.parts[s.key] = initial.id;
        state.locks[s.key] = false;
      }
    } else {
      // Sync active animation & expression pills from hash
      document.querySelectorAll("#anim-pills .pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.anim === state.anim);
      });
      document.querySelectorAll("#expr-pills .pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.expr === state.expr);
      });
    }

    filterCharacters();
    renderPartsInspector();
    renderAccessoriesTab();
    renderClothingTab();
    await syncActiveResources();
    requestAnimationFrame(animate);
  }

  init().catch((err) => {
    console.error("Failed to initialize AssetRizz Studio:", err);
    const stats = document.getElementById("stats-bar");
    if (stats) stats.textContent = "Failed to load catalog.json — check console.";
  });
})();
