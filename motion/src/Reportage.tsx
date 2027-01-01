// Gabarit « reportage » (01/01/2027, demande de Stéphane : « un style accompli, type reportage du journal de TF1 ») :
// vraies vidéos et vraies photos plein écran, pages des sources filmées avec le passage surligné, bandeaux sobres,
// infographie propre, carte satellite seulement pour situer. Coupes franches. Les plans et les horaires viennent de
// agent/reportage.py : ce fichier ne calcule aucune durée.
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { loadFont as mont } from "@remotion/google-fonts/Montserrat";
import { loadFont as barlow } from "@remotion/google-fonts/BarlowCondensed";

const TITRE = mont("normal", { weights: ["600", "700", "800", "900"], subsets: ["latin", "latin-ext"] }).fontFamily;
const LABEL = barlow("normal", { weights: ["600", "700"], subsets: ["latin", "latin-ext"] }).fontFamily;
const NUIT = "#0A1020", VITRE = "rgba(10,16,32,.86)", CLAIR = "#F4F6FA";
const FPS = 30;

type Pt = [number, number];
export type FondR = { src: string; W: number; H: number; b: [number, number, number, number]; genre: "pays" | "ville" | "monde"; nom: string; poly: Pt[][]; centre: Pt };
type Boite = { x: number; y: number; w: number; h: number };
export type DecorR = { a: number; type: "photo" | "video" | "capture" | "carte"; src?: string; flou?: string; credit?: string; portrait?: boolean;
  W?: number; H?: number; lignes?: Boite[]; surligne?: number; editeur?: string; date?: string; fond?: string; points?: { nom: string; lo: number; la: number }[] };
export type InfoR = { type: "titre" | "chiffre" | "date" | "comparaison" | "versus" | "liste" | "citation" | "mots" | "question"; a: number; bas?: boolean;
  titre?: string; texte?: string; valeur?: string; unite?: string; detail?: string; auteur?: string; items?: { nom: string; texte?: string; n?: number }[] };
export type SceneR = { debut: number; long: number; decors: DecorR[]; info?: InfoR | null; synthe?: { titre: string; detail?: string } | null; chapitre?: { n: number; titre: string } | null;
  mots: [string, number][]; sous: boolean; parole?: boolean; voix?: { src: string; f: number } | null; sons?: { src: string; f: number; gain: number }[] };
export type ScriptReportage = { marque: { nom: string; logo?: string | null; accent: string; rubrique: string; appel: string }; fonds: Record<string, FondR>; scenes: SceneR[]; total: number;
  musique?: string | null; volume_musique?: number; sources?: string | null; credits?: string | null };
export const dureeTotaleReportage = (p: ScriptReportage) => Math.max(30, p.total);

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const doux = Easing.bezier(0.16, 1, 0.3, 1), lin = Easing.linear;
const r = (t: number, a: number, b: number, v0 = 0, v1 = 1, e: (x: number) => number = doux) => interpolate(t, [a, b], [v0, v1], { ...cl, easing: e });
const nu = (x?: string) => (x || "").replace(/\*/g, "");
const tient = (txt: string, largeur: number, max: number, min = 34, k = 0.62) => Math.max(min, Math.min(max, largeur / Math.max(1, txt.length * k)));
const GAUCHE = 64, LARGE = 880; // marge gauche ; la droite reste libre pour les boutons de TikTok et de YouTube

/* ---------- décors : la matière du reportage ---------- */
const Media: React.FC<{ d: DecorR; t: number; dur: number; n: number; voile: number }> = ({ d, t, dur, n, voile }) => {
  const k = Math.min(1, t / Math.max(dur, 0.1)), sens = n % 2 ? 1 : -1; // mouvement lent, jamais arrêté
  const z = d.type === "video" ? 1.03 : n % 3 === 1 ? 1.17 - 0.1 * k : 1.05 + 0.1 * k, x = d.type === "video" ? 0 : sens * (1.6 - 3.2 * k);
  const img: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${z}) translateX(${x}%)` };
  return <AbsoluteFill style={{ background: "#000", overflow: "hidden" }}>
    {d.type === "video" ? <OffthreadVideo src={staticFile(d.src!)} muted style={img} /> : <Img src={staticFile(d.src!)} style={img} />}
    {voile > 0 && <AbsoluteFill style={{ background: `linear-gradient(100deg, rgba(8,13,28,.84) 0%, rgba(8,13,28,.62) 55%, rgba(8,13,28,.34) 100%)` }} />}
  </AbsoluteFill>;
};

const Capture: React.FC<{ d: DecorR; t: number; dur: number; n: number }> = ({ d, t, dur, n }) => {
  const L = d.lignes || [], W = d.W || 1080, H = d.H || 1600, base = 960 / W, haut = L.length ? Math.min(...L.map((l) => l.y)) : 0, bas = L.length ? Math.max(...L.map((l) => l.y + l.h)) : 300;
  const mil = (haut + bas) / 2, arr = Math.min(1.25, dur * 0.35), k = r(t, 0.1, arr, 0, 1, Easing.inOut(Easing.cubic)), z = 1 + 0.07 * r(t, arr * 0.8, dur, 0, 1, lin), rot = (n % 2 ? 1 : -1) * (7 - 4 * k);
  const VUE = 1010, cible = Math.max(0, Math.min(H * base - VUE, mil * base - VUE * 0.47)), y = cible * k, s0 = Math.max(arr, d.surligne ?? 0), pas = Math.min(0.55, Math.max(0.16, (dur - s0 - 0.4) / Math.max(1, L.length))), e = r(t, 0, 0.55);
  return <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 38%, #26365C 0%, ${NUIT} 72%)`, perspective: 1900, perspectiveOrigin: "50% 40%" }}>
    <div style={{ position: "absolute", left: 60, top: 268, width: 960, transform: `translateY(${(1 - e) * 260}px) rotateY(${rot}deg) rotateX(${3 - 2 * k}deg) scale(${z * (0.94 + 0.03 * e)})`, opacity: Math.min(1, e * 2), borderRadius: 18, overflow: "hidden", boxShadow: "0 60px 120px rgba(0,0,0,.6)", background: "#fff" }}>
      <div style={{ height: 74, background: "#E9EDF4", display: "flex", alignItems: "center", padding: "0 26px", gap: 12 }}>{["#C9D0DC", "#C9D0DC", "#C9D0DC"].map((c, i) => <div key={i} style={{ width: 16, height: 16, borderRadius: 9, background: c }} />)}
        <div style={{ marginLeft: 14, flex: 1, height: 44, borderRadius: 22, background: "#fff", color: "#3B4660", fontFamily: TITRE, fontWeight: 600, fontSize: 23, display: "flex", alignItems: "center", padding: "0 24px" }}>{d.credit}</div></div>
      <div style={{ position: "relative", height: VUE, overflow: "hidden", background: "#fff" }}>
        <div style={{ position: "absolute", left: 0, top: -y, width: 960, height: H * base }}>
          <Img src={staticFile(d.src!)} style={{ width: 960, height: H * base, display: "block" }} />
          {L.map((l, i) => <div key={i} style={{ position: "absolute", left: (l.x - 8) * base, top: (l.y - 3) * base, height: (l.h + 6) * base, width: (l.w + 16) * base * r(t, s0 + i * pas, s0 + (i + 1) * pas, 0, 1, lin), background: "#FFD93B", mixBlendMode: "multiply" }} />)}
        </div>
        <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 150, background: "linear-gradient(180deg, rgba(255,255,255,0), #fff)" }} />
      </div>
    </div>
  </AbsoluteFill>;
};

const my = (la: number) => Math.asinh(Math.tan((la * Math.PI) / 180));
const px = (f: FondR, lo: number, la: number): Pt => [((lo - f.b[0]) / (f.b[2] - f.b[0])) * f.W, ((my(f.b[3]) - my(la)) / (my(f.b[3]) - my(f.b[1]))) * f.H];
const Carte: React.FC<{ d: DecorR; f: FondR; t: number; dur: number; accent: string }> = ({ d, f, t, dur, accent }) => {
  const Q = d.points || [], c = px(f, ...f.centre), P = Q.map((q) => px(f, q.lo, q.la));
  const X = P.length ? P.reduce((s, v) => s + v[0], 0) / P.length : c[0], Y = P.length ? P.reduce((s, v) => s + v[1], 0) / P.length : c[1];
  const ecart = Math.max(1, ...P.map((v) => Math.max(Math.abs(v[0] - X) / 330, Math.abs(v[1] - Y) / 420)));
  const k = r(t, 0.15, Math.min(2.4, dur * 0.75), 0, 1, Easing.inOut(Easing.cubic)), z0 = f.genre === "ville" ? 0.78 : 0.72, z1 = P.length > 1 ? Math.max(0.72, Math.min(1.35, 1.2 / ecart)) : f.genre === "pays" && P.length ? 1.45 : 1.02;
  const z = z0 * Math.pow(z1 / z0, k) * (1 + 0.02 * r(t, 0, dur, 0, 1, lin)), CY = 830, dx = 560 / z, dh = CY / z + 90, db = (1920 - CY) / z + 90;
  const x = Math.min(Math.max(c[0] + (X - c[0]) * k, Math.min(dx, f.W / 2)), Math.max(f.W - dx, f.W / 2)), y = Math.min(Math.max(c[1] + (Y - c[1]) * k, Math.min(dh, f.H / 2)), Math.max(f.H - db, f.H / 2));
  const tr = r(t, 0.2, 1.5, 0, 1, Easing.inOut(Easing.cubic)), D = f.poly.map((p) => "M" + p.map(([a, b]) => px(f, a, b).map((v) => v.toFixed(1)).join(" ")).join("L") + "Z").join("");
  const nom = (txt: string, q: Pt, a: number, i: number) => { const e = r(t, a, a + 0.5), s = tient(txt, 620, 62, 36), l = txt.length * s * 0.66 + 56; return e <= 0 ? null : <g key={i} transform={`translate(${q[0]} ${q[1]}) scale(${1 / z})`} opacity={e}>
    <circle r={16 + 38 * (((t - a) % 1.8) / 1.8)} fill="none" stroke="#fff" strokeWidth={3} opacity={1 - ((t - a) % 1.8) / 1.8} /><circle r={15} fill={accent} stroke="#fff" strokeWidth={5} />
    <g transform={`translate(${-l / 2} ${38 + (1 - e) * 20})`}><rect width={l} height={s * 1.62} rx={8} fill={NUIT} opacity={0.93} /><rect width={9} height={s * 1.62} fill={accent} /><text x={l / 2 + 4} y={s * 1.17} textAnchor="middle" fontFamily={TITRE} fontWeight={800} fontSize={s} fill="#fff">{txt}</text></g></g>; };
  return <AbsoluteFill style={{ background: "#05070C", perspective: 1800, perspectiveOrigin: `540px ${CY}px`, overflow: "hidden" }}>
    <div style={{ position: "absolute", left: 540, top: CY, width: f.W, height: f.H, transformOrigin: "0 0", transform: `rotateX(${10 + 12 * k}deg) scale(${z}) translate(${-x}px,${-y}px)` }}>
      <Img src={staticFile(f.src)} style={{ width: f.W, height: f.H }} />
      <svg width={f.W} height={f.H} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        {D && <><path d={`M0 0H${f.W}V${f.H}H0Z${D}`} fillRule="evenodd" fill={NUIT} opacity={0.5 * tr} /><path d={D} fill={accent} opacity={0.14 * tr} /><path d={D} fill="none" stroke="#fff" strokeWidth={4.5 / z} pathLength={1} strokeDasharray={`${tr} 1`} strokeLinejoin="round" /></>}
        {P.length === 2 && (() => { const [a, b] = P, m: Pt = [(a[0] + b[0]) / 2 - (b[1] - a[1]) * 0.2, (a[1] + b[1]) / 2 + (b[0] - a[0]) * 0.2]; return <path d={`M${a[0]} ${a[1]}Q${m[0]} ${m[1]} ${b[0]} ${b[1]}`} fill="none" stroke={accent} strokeWidth={8 / z} pathLength={1} strokeDasharray={`${r(t, 0.9, 2.2)} 1`} strokeLinecap="round" />; })()}
        {Q.length ? Q.map((q, i) => nom(q.nom, P[i], 0.7 + i * 0.7, i)) : f.genre !== "monde" && nom(f.nom, c, 0.8, 0)}
      </svg>
    </div>
  </AbsoluteFill>;
};

/* ---------- habillage : bandeaux et infographie ---------- */
const Etiquette: React.FC<{ txt: string; k: number; accent: string; s?: number }> = ({ txt, k, accent, s = 40 }) => <div style={{ overflow: "hidden", display: "inline-block" }}><div style={{ transform: `translateX(${(k - 1) * 102}%)`, background: accent, color: "#fff", fontFamily: LABEL, fontWeight: 700, fontSize: s, lineHeight: 1.1, letterSpacing: 1.5, padding: "9px 22px 11px", textTransform: "uppercase", whiteSpace: "nowrap" }}>{txt}</div></div>;
const Synthe: React.FC<{ t: number; dur: number; titre: string; detail?: string; accent: string; tenir?: boolean }> = ({ t, dur, titre, detail, accent, tenir }) => {
  const f = tenir ? dur + 1 : Math.min(dur, 4.6), k = r(t, 0.25, 0.8) * (1 - r(t, f - 0.4, f - 0.05)), s = tient(titre, 720, 54, 34);
  return k <= 0 ? null : <div style={{ position: "absolute", left: GAUCHE, top: 1150, display: "flex", alignItems: "stretch", clipPath: `inset(0 ${(1 - k) * 100}% 0 0)` }}><div style={{ width: 12, background: accent }} />
    <div style={{ background: VITRE, padding: "16px 32px 18px 24px", maxWidth: 800 }}><div style={{ fontFamily: TITRE, fontWeight: 800, fontSize: s, lineHeight: 1.2, color: "#fff" }}>{titre}</div>{detail && <div style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 36, lineHeight: 1.2, color: "#C6D0E4", marginTop: 4 }}>{detail}</div>}</div></div>;
};
const compte = (v: string, k: number) => { const m = v.match(/^([+\-−]?)(\d[\d\s\u00a0\u202f]*)(,\d+)?$/); if (!m || k >= 1) return v; return m[1] + String(Math.round(Number(m[2].replace(/\D/g, "")) * k)).replace(/\B(?=(\d{3})+$)/g, "\u202f") + (m[3] || ""); };
const Riche: React.FC<{ x: string; c: string }> = ({ x, c }) => <>{x.split("*").map((m, i) => <span key={i} style={i % 2 ? { color: c } : undefined}>{m}</span>)}</>;

const Info: React.FC<{ i: InfoR; t: number; dur: number; accent: string; rubrique: string }> = ({ i, t, dur, accent, rubrique }) => {
  const a = i.a, k = r(t, a, a + 0.55), monte = (d: number): React.CSSProperties => ({ opacity: r(t, a + d, a + d + 0.3, 0, 1, lin), transform: `translateY(${(1 - r(t, a + d, a + d + 0.6)) * 46}px)` });
  const bloc = (haut: number, enfants: React.ReactNode) => <div style={{ position: "absolute", left: GAUCHE, top: haut, width: LARGE, color: "#fff" }}>{enfants}</div>;
  const Tete: React.FC<{ x?: string }> = ({ x }) => (x ? <div style={{ marginBottom: 26 }}><Etiquette txt={x} k={k} accent={accent} s={44} /></div> : null);
  if (i.type === "titre") { const x = i.texte || "", q = nu(x).length, s = q > 85 ? 74 : q > 58 ? 86 : q > 34 ? 102 : 124; return bloc(i.bas ? 1000 : 770, <><Etiquette txt={rubrique} k={r(t, 0.05, 0.5)} accent={accent} s={42} /><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: s, lineHeight: 1.1, letterSpacing: -2, marginTop: 24, textShadow: "0 6px 40px rgba(0,0,0,.75)" }}>{x.split(" ").map((m, j) => <span key={j} style={{ display: "inline-block", overflow: "hidden", paddingBottom: 12, marginBottom: -12, marginRight: ".26em" }}><span style={{ display: "inline-block", transform: `translateY(${(1 - r(t, 0.12 + j * 0.045, 0.6 + j * 0.045)) * 115}%)`, color: /\*/.test(m) ? accent : undefined }}>{nu(m)}</span></span>)}</div></>); }
  if (i.type === "question") return bloc(760, <><div style={{ width: 150 * k, height: 12, background: accent, marginBottom: 34 }} /><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: nu(i.texte).length > 60 ? 76 : 98, lineHeight: 1.12, letterSpacing: -2, textShadow: "0 6px 40px rgba(0,0,0,.7)", ...monte(0) }}>{nu(i.texte)}</div><div style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 50, color: "#D7DEEC", marginTop: 28, ...monte(0.5) }}>Réponds en commentaire</div></>);
  if (i.type === "chiffre") { const v = i.valeur || ""; return bloc(600, <><Tete x={i.titre} /><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: tient(v, LARGE, 236, 84, 0.61), lineHeight: 1.05, letterSpacing: -5, whiteSpace: "nowrap", ...monte(0) }}>{compte(v, r(t, a, a + 0.9, 0, 1, Easing.out(Easing.cubic)))}</div>{i.unite && <div style={{ fontFamily: TITRE, fontWeight: 800, fontSize: tient(i.unite, LARGE, 74, 42), lineHeight: 1.2, ...monte(0.12) }}>{i.unite}</div>}
    <div style={{ height: 6, background: "rgba(255,255,255,.22)", marginTop: 30 }}><div style={{ height: 6, width: `${r(t, a + 0.15, a + 1.3) * 100}%`, background: accent }} /></div>{i.detail && <div style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 46, lineHeight: 1.25, color: "#D7DEEC", marginTop: 22, ...monte(0.35) }}>{i.detail}</div>}</>); }
  if (i.type === "date") return bloc(690, <><div style={{ display: "flex", alignItems: "center", gap: 0, marginBottom: 30 }}><div style={{ width: 26, height: 26, borderRadius: 14, background: accent, transform: `scale(${k})` }} /><div style={{ height: 5, width: r(t, a + 0.1, a + 1.1, 0, 820), background: "rgba(255,255,255,.55)" }} /></div><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: tient(i.valeur || "", LARGE, 150, 66), lineHeight: 1.1, letterSpacing: -3, ...monte(0) }}>{i.valeur}</div>{i.detail && <div style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 52, lineHeight: 1.22, color: "#D7DEEC", marginTop: 14, ...monte(0.25) }}>{i.detail}</div>}</>);
  if (i.type === "comparaison") { const I = i.items || [], m = Math.max(1e-9, ...I.map((x) => Math.abs(x.n || 0))), pas = Math.min(1.1, Math.max(0.35, (dur - a - 1.2) / Math.max(1, I.length))); return bloc(I.length > 3 ? 430 : 520, <><Tete x={i.titre} />{I.map((x, j) => { const q = r(t, a + 0.2 + j * pas, a + 1.1 + j * pas), der = j === I.length - 1; return <div key={j} style={{ marginBottom: 34, opacity: Math.min(1, q * 4) }}><div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 10 }}><span style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 48, color: "#E3E8F2" }}>{x.nom}</span><span style={{ fontFamily: TITRE, fontWeight: 900, fontSize: 54, whiteSpace: "nowrap" }}>{x.texte}</span></div><div style={{ height: 54, background: "rgba(255,255,255,.14)" }}><div style={{ height: 54, width: `${Math.max(1.5, (100 * Math.abs(x.n || 0)) / m) * q}%`, background: der ? accent : CLAIR }} /></div></div>; })}{i.detail && <div style={{ fontFamily: LABEL, fontWeight: 600, fontSize: 38, color: "#C6D0E4" }}>{i.detail}</div>}</>); }
  if (i.type === "versus") { const I = (i.items || []).slice(0, 2), b = Math.max(a + 0.7, a + (dur - a) * 0.42); return bloc(560, <><Tete x={i.titre} />{I.map((x, j) => { const q = r(t, j ? b : a + 0.1, (j ? b : a + 0.1) + 0.6); return <div key={j} style={{ background: j ? accent : VITRE, padding: "26px 34px 30px", marginBottom: 18, clipPath: `inset(0 ${(1 - q) * 100}% 0 0)` }}><div style={{ fontFamily: LABEL, fontWeight: 700, fontSize: 42, letterSpacing: 1.5, textTransform: "uppercase", color: j ? "#fff" : "#C6D0E4" }}>{x.nom}</div><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: tient(x.texte || "", 800, 82, 44), lineHeight: 1.15 }}>{x.texte}</div></div>; })}</>); }
  if (i.type === "liste") { const I = (i.items || []).slice(0, 5), pas = Math.max(0.3, (dur - a - 0.7) / Math.max(1, I.length)); return bloc(I.length > 3 ? 460 : 540, <><Tete x={i.titre} />{I.map((x, j) => { const q = r(t, a + 0.15 + j * pas, a + 0.65 + j * pas); return <div key={j} style={{ display: "flex", alignItems: "center", background: VITRE, marginBottom: 14, padding: "20px 28px 22px 0", clipPath: `inset(0 ${(1 - q) * 100}% 0 0)` }}><div style={{ width: 10, alignSelf: "stretch", background: accent, margin: "-20px 26px -22px 0" }} /><div style={{ flex: 1, fontFamily: TITRE, fontWeight: 700, fontSize: x.nom.length > 34 ? 40 : 48, lineHeight: 1.22 }}>{x.nom}</div>{x.texte && <div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: 46, marginLeft: 20, whiteSpace: "nowrap" }}>{x.texte}</div>}</div>; })}</>); }
  if (i.type === "citation") { const x = i.texte || "", s = x.length > 170 ? 50 : x.length > 110 ? 58 : x.length > 60 ? 68 : 82, W = x.split(" "), vit = Math.max(0.03, Math.min(0.2, (dur - a - 1) / W.length)); return bloc(520, <><div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: 190, lineHeight: 0.8, height: 108, color: accent, opacity: k }}>«</div><div style={{ fontFamily: TITRE, fontWeight: 700, fontSize: s, lineHeight: 1.3 }}>{W.map((m, j) => <span key={j} style={{ opacity: r(t, a + j * vit, a + j * vit + 0.35, 0.16, 1, lin) }}>{m} </span>)}</div><div style={{ display: "flex", alignItems: "center", gap: 20, marginTop: 34, ...monte(0.3) }}><div style={{ width: 70, height: 7, background: accent }} /><div style={{ fontFamily: LABEL, fontWeight: 700, fontSize: 46, lineHeight: 1.15, color: "#E3E8F2" }}>{i.auteur}</div></div></>); }
  const x = i.texte || ""; // mots : l'idée de la phrase, posée sur l'image
  return <div style={{ position: "absolute", left: GAUCHE, top: 1040, width: LARGE, display: "flex", alignItems: "flex-end", height: 250 }}><div style={{ display: "flex", alignItems: "stretch", clipPath: `inset(0 ${(1 - k) * 100}% 0 0)` }}><div style={{ width: 12, background: accent }} /><div style={{ background: VITRE, color: "#fff", padding: "20px 34px 24px 26px", fontFamily: TITRE, fontWeight: 900, fontSize: nu(x).length > 44 ? 50 : nu(x).length > 24 ? 60 : 78, lineHeight: 1.16, letterSpacing: -1 }}><Riche x={x} c="#FFC24A" /></div></div></div>;
};

/* ---------- sous-titres ---------- */
const lignesST = (M: [string, number][]) => { const G: number[][] = [[]]; M.forEach(([w], i) => { const g = G[G.length - 1], l = g.reduce((s, k) => s + M[k][0].length + 1, 0) + w.length, av = i ? M[i - 1][0] : "", colle = /\d$/.test(av) && /^\d/.test(w); if (g.length && !colle && ((/[.?!:]$/.test(av) && l > 14) || l > 44)) G.push([i]); else g.push(i); }); return G; };
const SousTitres: React.FC<{ s: SceneR; t: number }> = ({ s, t }) => {
  if (!s.sous || !s.mots.length) return null;
  const G = lignesST(s.mots); let g = G[0];
  G.forEach((q) => { if (t >= s.mots[q[0]][1] - 0.05) g = q; });
  return <div style={{ position: "absolute", left: 70, right: 150, top: 1350, height: 170, display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center", fontFamily: TITRE, fontWeight: 800, fontSize: 50, lineHeight: 1.28, color: "#fff", textShadow: "0 2px 5px rgba(0,0,0,.95), 0 0 22px rgba(0,0,0,.85)" }}><div>{g.map((k) => <span key={k} style={{ opacity: t >= s.mots[k][1] - 0.06 ? 1 : 0.55 }}>{s.mots[k][0]} </span>)}</div></div>;
};

const LOURD = ["chiffre", "date", "comparaison", "versus", "liste", "citation", "question"];
const Scene: React.FC<{ p: ScriptReportage; s: SceneR; n: number; f: number }> = ({ p, s, n, f }) => {
  const t = f / FPS, dur = s.long / FPS, lourd = !!s.info && LOURD.includes(s.info.type), accent = p.marque.accent;
  return <AbsoluteFill>
    {s.decors.map((d, j) => { const fin = s.decors[j + 1]?.a ?? s.long; if (f < d.a || f >= fin) return null; const u = (f - d.a) / FPS, dd = (fin - d.a) / FPS, F = d.fond ? p.fonds[d.fond] : null;
      return <Sequence key={j} from={d.a} durationInFrames={fin - d.a} layout="none">{d.type === "capture" ? <Capture d={d} t={u} dur={dd} n={n + j} /> : d.type === "carte" && F ? <Carte d={d} f={F} t={u} dur={dd} accent={accent} /> : <Media d={d} t={u} dur={dd} n={n * 2 + j} voile={lourd ? 1 : 0} />}
        <AbsoluteFill style={{ background: s.parole ? "linear-gradient(180deg, rgba(6,10,20,.35) 0%, rgba(6,10,20,0) 14%, rgba(6,10,20,0) 56%, rgba(6,10,20,.55) 72%, rgba(6,10,20,.8) 90%)" : "linear-gradient(180deg, rgba(6,10,20,.6) 0%, rgba(6,10,20,.05) 17%, rgba(6,10,20,0) 48%, rgba(6,10,20,.5) 68%, rgba(6,10,20,.86) 88%)" }} />
        {d.type !== "capture" && d.credit && <div style={{ position: "absolute", left: GAUCHE, top: 1552, width: 830, fontFamily: LABEL, fontWeight: 600, fontSize: 25, lineHeight: 1.2, color: "rgba(255,255,255,.72)" }}>{d.credit}</div>}
        {d.type === "capture" && <Synthe t={u} dur={99} titre={d.editeur || ""} detail={d.date} accent={accent} />}</Sequence>; })}
    {lourd && s.decors.some((d) => d.type === "carte") && <AbsoluteFill style={{ background: NUIT, opacity: 0.62 * r(t, 0, 0.4) }} />}
    {s.info?.type === "titre" && <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,10,20,0) 25%, rgba(6,10,20,.72) 60%)" }} />}
    {s.info && <Info i={s.info} t={t} dur={dur} accent={accent} rubrique={p.marque.rubrique} />}
    {s.synthe && !lourd && s.info?.type !== "titre" && s.info?.type !== "mots" && s.decors[0]?.type !== "capture" && <Synthe t={t} dur={dur} tenir={s.parole} titre={s.synthe.titre} detail={s.synthe.detail} accent={accent} />}
  </AbsoluteFill>;
};
const Fin: React.FC<{ p: ScriptReportage; t: number }> = ({ p, t }) => <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 36%, #26365C 0%, ${NUIT} 72%)` }}>
  <div style={{ position: "absolute", left: 0, right: 0, top: 480, display: "flex", flexDirection: "column", alignItems: "center", gap: 44 }}>{p.marque.logo ? <Img src={staticFile(p.marque.logo)} style={{ width: 360, borderRadius: 18, opacity: r(t, 0, 0.4), transform: `scale(${r(t, 0, 0.9, 0.92, 1)})` }} /> : <div style={{ fontFamily: TITRE, fontWeight: 900, fontSize: 92, lineHeight: 1.1, letterSpacing: -2, color: "#fff", textAlign: "center", width: 860, opacity: r(t, 0, 0.4) }}>{p.marque.nom}</div>}<Etiquette txt={p.marque.appel} k={r(t, 0.35, 0.9)} accent={p.marque.accent} s={58} /></div>
  <div style={{ position: "absolute", left: 90, right: 90, top: 1130, textAlign: "center", fontFamily: LABEL, fontWeight: 600, fontSize: 30, lineHeight: 1.45, color: "#C6D0E4", opacity: r(t, 0.5, 0.9, 0, 1, lin) }}>{p.sources && <div>{p.sources}</div>}{p.credits && <div style={{ fontSize: 26, opacity: 0.85, marginTop: 14 }}>{p.credits}</div>}</div>
</AbsoluteFill>;

export const Reportage: React.FC<ScriptReportage> = (p) => {
  const f = useCurrentFrame(), S = p.scenes; let i = 0;
  S.forEach((s, k) => { if (f >= s.debut) i = k; });
  const s = S[i], fini = i === S.length - 1, accent = p.marque.accent, vol = p.volume_musique ?? 0.1;
  const c = [...S.slice(0, i + 1)].reverse().find((x) => x.chapitre), tc = c ? (f - c.debut) / FPS : 0, premier = c && S.find((x) => x.chapitre) === c;
  return <AbsoluteFill style={{ background: "#000" }}>
    {S.map((x, k) => f >= x.debut && f < x.debut + x.long && <Sequence key={k} from={x.debut} durationInFrames={x.long} layout="none">{k === S.length - 1 ? <Fin p={p} t={(f - x.debut) / FPS} /> : <Scene p={p} s={x} n={k} f={f - x.debut} />}</Sequence>)}
    {!fini && <>
      <div style={{ position: "absolute", left: GAUCHE, right: GAUCHE, top: 112, height: 6, background: "rgba(255,255,255,.28)" }}><div style={{ height: 6, width: `${(100 * f) / S[S.length - 1].debut}%`, background: accent }} /></div>
      {p.marque.logo ? <Img src={staticFile(p.marque.logo)} style={{ position: "absolute", right: GAUCHE, top: 142, width: 118, borderRadius: 8 }} /> : <div style={{ position: "absolute", right: GAUCHE, top: 146, background: accent, color: "#fff", fontFamily: LABEL, fontWeight: 700, fontSize: 32, lineHeight: 1.05, padding: "9px 16px 11px", textAlign: "center", width: 170 }}>{p.marque.nom}</div>}
      {c && s.info?.type !== "titre" && <div style={{ position: "absolute", left: GAUCHE, top: 146, maxWidth: 730, display: "flex", alignItems: "stretch", clipPath: `inset(0 ${(1 - r(tc, 0.1, 0.7)) * 100}% 0 0)` }}><div style={{ background: accent, color: "#fff", fontFamily: TITRE, fontWeight: 900, fontSize: 38, padding: "10px 18px" }}>{c.chapitre!.n}</div><div style={{ background: VITRE, color: "#fff", fontFamily: TITRE, fontWeight: 700, fontSize: 34, lineHeight: 1.2, padding: "12px 24px", display: "flex", alignItems: "center" }}>{c.chapitre!.titre}</div></div>}
      <SousTitres s={s} t={(f - s.debut) / FPS} /></>}
    {c && !premier && tc < 0.7 && <AbsoluteFill style={{ overflow: "hidden" }}><div style={{ position: "absolute", top: -200, bottom: -200, width: 620, left: r(tc, 0, 0.62, -760, 1500, Easing.inOut(Easing.quad)), background: `linear-gradient(90deg, ${accent}00, ${accent} 30%, #fff 50%, ${accent} 70%, ${accent}00)`, transform: "skewX(-14deg)", opacity: 0.94 }} /></AbsoluteFill>}
    {S.map((x, k) => x.voix && <Sequence key={`v${k}`} from={x.voix.f} layout="none"><Audio src={staticFile(x.voix.src)} /></Sequence>)}
    {S.flatMap((x, k) => (x.sons || []).map((q, j) => <Sequence key={`b${k}-${j}`} from={Math.max(0, q.f)} layout="none"><Audio src={staticFile(q.src)} volume={q.gain} /></Sequence>))}
    {p.musique && <Audio loop loopVolumeCurveBehavior="extend" src={staticFile(p.musique)} volume={(q) => vol * interpolate(q, [0, 12, Math.max(13, p.total - 40), Math.max(14, p.total)], [0, 1, 1, 0], cl)} />}
  </AbsoluteFill>;
};
