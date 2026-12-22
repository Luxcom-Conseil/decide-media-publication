/** Vidéo longue DECIDE MEDIA, 16:9. Nouvel habillage du 22/12/2026 : frise en travelling, chiffres roulants qui
 *  s'écrasent, points qui se regroupent, surlignage au feutre. Mouvements adaptés de video-shotcraft
 *  (timeline-travel, slam-entrance-moves, DigitRoll, marker-underline-title). */
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, OffthreadVideo, Sequence, interpolate, random, spring, staticFile, useCurrentFrame, delayRender, continueRender } from "remotion";

const FPS = 30, W = 1920, H = 1080, O = "#ff6a00", CREME = "#f3eee4", N = "#0d0c0b";
type Scene = { type: string; voix?: string; duree_voix?: number; [k: string]: any };
export type LongScript = { titre: string; segments: Scene[] };
const f = (n: string) => staticFile(`long/${n}`);
const PAUSE = 0.22;
const duree = (s: Scene) => Math.round((s.type === "chapitre" ? 1.35 : s.type === "extrait" ? s.duree_clip : (s.duree_voix ?? 2) + PAUSE + (s.type === "fin" ? 0.9 : 0)) * FPS);
export const dureeLong = (s: LongScript) => Math.max(1, s.segments.reduce((t, x) => t + duree(x), 0));
const lim = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const sort = Easing.bezier(0.16, 1, 0.3, 1);
const va = (fr: number, a: number, d: number, e = sort) => interpolate(fr, [a, a + d], [0, 1], { ...lim, easing: e });

const Polices: React.FC = () => {
  const [h] = React.useState(() => delayRender("polices"));
  React.useEffect(() => {
    Promise.all([new FontFace("Anton", `url(${f("Anton-Regular.ttf")})`).load(), new FontFace("Montserrat", `url(${f("Montserrat-wght.ttf")})`, { weight: "100 900" }).load()])
      .then((l) => { l.forEach((x) => (document as any).fonts.add(x)); continueRender(h); });
  }, [h]);
  return null;
};
const ANTON = "Anton", MONT = "Montserrat";

const CREDITS: Record<string, string> = {
  "makenene-market": "Marché de Makénéné, 2014 · SarahTz · CC BY 2.0 · recadrée", "makenene-2": "Marché de Makénéné, 2014 · SarahTz · CC BY 2.0 · recadrée",
  "nkongsamba-01": "Nkongsamba, 2018 · Gtankam · CC BY-SA 4.0 · recadrée", "nkongsamba-02": "Nkongsamba, 2018 · Gtankam · CC BY-SA 4.0 · recadrée",
  "dschang-lac": "Lac municipal de Dschang, 2022 · Sid Mbog · CC BY-SA 4.0 · recadrée",
  palais: "Palais des Congrès, Yaoundé, 2006 · Ruediger Nassauer · domaine public", yaounde: "Yaoundé, 2022 · Kateregga1 · CC BY-SA 4.0 · recadrée",
};

/** Photos préparées d'avance (ffmpeg) : <photo>-f0 nette, -f1, -f2, -f5 floutées. Le flou calculé à chaque image ralentissait trop le rendu. */
const Fond: React.FC<{ photo?: string; fr: number; n: number; sombre?: number; flou?: number }> = ({ photo, fr, n, sombre = 0.8, flou = 5 }) => (
  <AbsoluteFill style={{ background: N }}>
    {photo && <Img src={f(`${photo}-f${flou}.jpg`)} style={{ position: "absolute", inset: -60, width: W + 120, height: H + 120, objectFit: "cover", transform: `scale(${1.04 + 0.07 * (fr / n)}) translateX(${-14 * (fr / n)}px)` }} />}
    <AbsoluteFill style={{ background: `rgba(13,12,11,${sombre})` }} />
    <div style={{ position: "absolute", width: 1300, height: 1300, left: -500 + 60 * Math.sin(fr / 50), top: 380, borderRadius: "50%", background: "radial-gradient(circle, rgba(255,106,0,.20), rgba(255,106,0,0) 65%)" }} />
    <AbsoluteFill style={{ opacity: 0.1, backgroundImage: "radial-gradient(rgba(255,255,255,.55) 1.2px, transparent 1.6px)", backgroundSize: "26px 26px", backgroundPosition: `${-fr * 0.35}px 0` }} />
  </AbsoluteFill>
);

const Cadre: React.FC<{ rubrique?: string; credit?: string; p: number }> = ({ rubrique, credit, p }) => (
  <>
    <Img src={f("logo-decide-media.jpg")} style={{ position: "absolute", left: 60, top: 46, width: 132 }} />
    {rubrique && <div style={{ position: "absolute", right: 60, top: 58, display: "flex", alignItems: "center", gap: 16, font: `800 27px ${MONT}`, color: "#fff", textTransform: "uppercase", letterSpacing: 1 }}><span style={{ width: 46, height: 8, background: O }} />{rubrique}</div>}
    {credit && <div style={{ position: "absolute", left: 60, bottom: 26, font: `500 19px ${MONT}`, color: "rgba(255,255,255,.62)" }}>Photo : {credit}, Wikimedia Commons</div>}
    <div style={{ position: "absolute", left: 0, bottom: 0, height: 9, width: W * p, background: O }} />
  </>
);

/** Texte mot à mot ; *mot* = surligné au feutre orange. */
const Mots: React.FC<{ t: string; fr: number; debut?: number; pas?: number; style: React.CSSProperties }> = ({ t, fr, debut = 0, pas = 2, style }) => {
  let k = 0;
  return <div style={style}>{t.split("*").map((bout, i) => {
    const mots = bout.split(" ").filter(Boolean), fort = i % 2 === 1, d0 = debut + k * pas;
    const el = mots.map((m, j) => { const a = va(fr, debut + k++ * pas, 11); return <span key={j} style={{ display: "inline-block", marginRight: ".24em", opacity: a, transform: `translateY(${(1 - a) * 44}px) rotate(${(1 - a) * 2.5}deg)` }}>{m}</span>; });
    if (!fort) { const colle = /^[.,;:?!]/.test(bout); return <React.Fragment key={i}>{colle ? <span style={{ marginLeft: "-.2em" }}>{el}</span> : el}</React.Fragment>; }
    const m = va(fr, d0 + mots.length * pas + 6, 10, Easing.out(Easing.cubic));
    return <span key={i} style={{ position: "relative", display: "inline-block", color: "#fff" }}>
      <span style={{ position: "absolute", left: "-.12em", right: ".1em", top: ".12em", bottom: ".04em", background: O, transformOrigin: "0 60%", transform: `scaleX(${m}) rotate(-.7deg)`, clipPath: "polygon(0 9%, 34% 0, 71% 6%, 100% 2%, 99% 92%, 62% 100%, 25% 94%, 1% 99%)" }} />
      <span style={{ position: "relative" }}>{el}</span></span>;
  })}</div>;
};

/** Chiffre qui roule puis s'écrase, avec onde de choc et secousse courte. */
const CHOC = 15;
const Roule: React.FC<{ v: string; fr: number; taille: number }> = ({ v, fr, taille }) => {
  const h = taille * 1.24;
  return <span style={{ display: "inline-flex", height: h, overflow: "hidden" }}>{v.split("").map((c, i) => {
    const n = Number(c); const t = va(fr, i * 3, CHOC + 2, Easing.bezier(0.3, 0.7, 0.2, 1));
    return <span key={i} style={{ display: "block", transform: `translateY(${-(10 + n) * t * h}px)` }}>{Array.from({ length: 20 }, (_, j) => <span key={j} style={{ display: "block", height: h, lineHeight: `${h}px`, textAlign: "center" }}>{j % 10}</span>)}</span>;
  })}</span>;
};
const secousse = (fr: number) => { const t = fr - CHOC; if (t < 0 || t > 6) return "none"; const a = 15 * Math.exp(-t * 0.7); return `translate(${a * 0.4 * (random("x" + t) * 2 - 1)}px, ${t === 0 ? a : a * (random("y" + t) * 2 - 1)}px)`; };

const Chiffre: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr, n }) => {
  const e = va(fr, 0, 16), r = spring({ frame: fr - CHOC, fps: FPS, config: { damping: 11, stiffness: 240 } });
  const z = fr < CHOC ? interpolate(fr, [0, CHOC], [1.7, 0.94], { easing: Easing.in(Easing.quad) }) : 0.94 + 0.06 * r, o = va(fr, CHOC, 18, Easing.linear);
  return <AbsoluteFill style={{ transform: secousse(fr) }}>
    <div style={{ position: "absolute", right: 0, top: 0, width: 1010, height: H, overflow: "hidden", clipPath: `polygon(${100 - 84 * e}% 0, 100% 0, 100% 100%, ${100 - 100 * e}% 100%)` }}>
      <Img src={f(s.photo + "-f0.jpg")} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${1.16 - 0.1 * (fr / n)})` }} />
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(13,12,11,.88), rgba(13,12,11,.05) 45%, rgba(13,12,11,.05) 78%, rgba(13,12,11,.85))" }} />
    </div>
    <div style={{ position: "absolute", right: 60, bottom: 74, textAlign: "right", opacity: va(fr, 12, 10), transform: `translateX(${(1 - va(fr, 12, 14)) * 80}px)` }}>
      <div style={{ font: `400 74px ${ANTON}`, color: "#fff", textTransform: "uppercase" }}>{s.lieu}</div>
      <div style={{ font: `700 34px ${MONT}`, color: O }}>{s.date}</div>
    </div>
    <div style={{ position: "absolute", left: 120, top: 150, transform: `scale(${z})`, transformOrigin: "20% 60%", font: `400 430px ${ANTON}`, lineHeight: 1, color: O }}><Roule v={s.grand} fr={fr} taille={430} /></div>
    {o > 0 && o < 1 && <div style={{ position: "absolute", left: 250 - 700 * o, top: 420 - 700 * o, width: 1400 * o, height: 1400 * o, borderRadius: "50%", border: `${9 * (1 - o) + 1}px solid #fff`, opacity: 0.8 * (1 - o) }} />}
    <div style={{ position: "absolute", left: 124, top: 660, width: 880 }}>
      <Mots t={s.suffixe} fr={fr} debut={CHOC + 2} style={{ font: `400 ${s.suffixe.length > 20 ? 72 : 84}px ${ANTON}`, lineHeight: 1.1, color: "#fff", textTransform: "uppercase" }} />
      <Mots t={s.petit} fr={fr} debut={CHOC + 22} pas={1.5} style={{ marginTop: 16, font: `700 35px ${MONT}`, lineHeight: 1.35, color: CREME, width: 790 }} />
      <div style={{ marginTop: 10, font: `600 25px ${MONT}`, color: "rgba(255,255,255,.6)", opacity: va(fr, 50, 12) }}>{s.ref}</div>
    </div>
  </AbsoluteFill>;
};

const Points: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr, n }) => {
  const tot = s.gauche + s.droite, tri = Math.min(n * 0.42, 95), T = tot > 20 ? 62 : 92, G = T + (tot > 20 ? 18 : 24), col = tot > 20 ? 9 : 5;
  const rangs = Math.ceil(s.gauche / col), y0 = 560 - (rangs * G) / 2;
  return <>
    <Mots t={s.titre} fr={fr} style={{ position: "absolute", left: 120, top: 178, font: `400 100px ${ANTON}`, color: "#fff", textTransform: "uppercase" }} />
    {Array.from({ length: tot }, (_, i) => {
      const seul = i >= s.gauche, a = spring({ frame: fr - i * (tot > 20 ? 0.7 : 1.6), fps: FPS, config: { damping: 12, stiffness: 190 } });
      const m = spring({ frame: fr - tri - (seul ? 5 : random("d" + i) * 6), fps: FPS, config: { damping: 15, stiffness: 95 } });
      const x1 = 300 + random("a" + i) * 1320, y1 = 340 + random("b" + i) * 420;
      const x2 = seul ? 1420 : 130 + (i % col) * G, y2 = seul ? 490 : y0 + Math.floor(i / col) * G, t = seul ? 140 : T;
      return <div key={i} style={{ position: "absolute", left: x1 + (x2 - x1) * m, top: y1 + (y2 - y1) * m + Math.sin(fr / 14 + i) * 4 * (1 - m), width: T + (t - T) * m, height: T + (t - T) * m, borderRadius: "50%", background: seul ? O : CREME, transform: `scale(${a})`, boxShadow: seul ? `0 0 ${50 * m}px rgba(255,106,0,.7)` : "none" }} />;
    })}
    {s.droite === 0 && <div style={{ position: "absolute", left: 1420, top: 490, width: 140, height: 140, borderRadius: "50%", border: `7px dashed ${O}`, boxSizing: "border-box", opacity: va(fr, tri + 8, 10), transform: `rotate(${fr * 0.7}deg)` }} />}
    {[[s.gauche, s.lg, 860, CREME], [s.droite, s.ld, 1420, O]].map(([v, l, x, c]: any, i) => { const a = va(fr, tri + 12 + i * 7, 12); return <div key={i} style={{ position: "absolute", left: i ? x + 170 : x, top: i ? 455 : 430, opacity: a, transform: `scale(${1.5 - 0.5 * a})`, transformOrigin: "0 60%" }}><div style={{ font: `400 ${i ? 170 : 220}px ${ANTON}`, lineHeight: 1.1, color: c }}>{v}</div><div style={{ font: `800 36px ${MONT}`, color: "#fff" }}>{l}</div></div>; })}
    <Mots t={s.petit} fr={fr} debut={tri + 24} pas={1.5} style={{ position: "absolute", left: 124, top: 880, font: `600 33px ${MONT}`, color: CREME, opacity: .85 }} />
  </>;
};

const Frise: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr, n }) => {
  const E: string[][] = s.etapes, GAP = 1050, fin = n * 0.74, Y = 690;
  // quatre arrêts courts calés sur les noms dits (premier tiers), puis départ rapide vers 2026
  const reperes = [0, n * 0.12, n * 0.18, n * 0.25, n * 0.31, n * 0.37, n * 0.43, n * 0.68, fin];
  const cam = interpolate(fr, reperes, [0, 0, GAP, GAP, 2 * GAP, 2 * GAP, 3 * GAP, 3 * GAP, 4 * GAP], { ...lim, easing: Easing.inOut(Easing.cubic) });
  const v = Math.abs(interpolate(fr + 1, reperes, [0, 0, GAP, GAP, 2 * GAP, 2 * GAP, 3 * GAP, 3 * GAP, 4 * GAP], { ...lim, easing: Easing.inOut(Easing.cubic) }) - cam);
  const zoom = 1 + 0.14 * va(fr, fin, 14);
  return <AbsoluteFill style={{ transform: `scale(${zoom})`, transformOrigin: "50% 58%" }}>
    {E.map((e, i) => { const d = Math.abs(cam - i * GAP) / GAP; return <div key={i} style={{ position: "absolute", left: 360 + (i * GAP - cam) * 0.4, width: 1200, top: 90, textAlign: "center", font: `400 440px ${ANTON}`, lineHeight: 1.2, color: "#fff", opacity: Math.max(0, 0.11 * (1 - d * 1.5)) }}>{e[0]}</div>; })}
    <div style={{ position: "absolute", left: 0, top: 0, transform: `translateX(${-cam}px)`, filter: v > 12 ? `blur(${Math.min(5, v / 34)}px)` : "none" }}>
      <div style={{ position: "absolute", left: -400, top: Y - 3, width: 4 * GAP + 2800, height: 6, background: "rgba(255,255,255,.28)" }} />
      {Array.from({ length: 60 }, (_, i) => <div key={i} style={{ position: "absolute", left: i * 105 - 90, top: Y - 14, width: 3, height: 28, background: "rgba(255,255,255,.28)" }} />)}
      {E.map((e, i) => { const der = i === E.length - 1, dep = i === 0 ? 0 : reperes[2 * i] - 7, a = spring({ frame: fr - dep, fps: FPS, config: { damping: 11, stiffness: 160, mass: 0.9 } });
        return <div key={i} style={{ position: "absolute", left: 960 + i * GAP, top: 0 }}>
          <div style={{ position: "absolute", left: -17, top: Y - 17, width: 34, height: 34, borderRadius: 17, background: der ? O : "#fff", transform: `scale(${a})`, boxShadow: `0 0 34px ${der ? O : "rgba(255,255,255,.5)"}` }} />
          <div style={{ position: "absolute", left: -330, top: Y - 330, width: 660, height: 270, boxSizing: "border-box", padding: "34px 40px", background: der ? O : CREME, color: der ? "#fff" : N, transformOrigin: "50% 100%", transform: `scaleY(${a}) scaleX(${0.85 + 0.15 * a})`, opacity: Math.min(1, a * 2) }}>
            <div style={{ font: `400 92px ${ANTON}`, lineHeight: 1.15, textTransform: "uppercase" }}>{e[1]}</div>
            <div style={{ font: `700 38px ${MONT}`, marginTop: 12 }}>{e[2]}</div></div>
          <div style={{ position: "absolute", left: -200, width: 400, top: Y + 44, textAlign: "center", font: `400 84px ${ANTON}`, color: der ? O : "#fff", opacity: a }}>{e[0]}</div>
        </div>; })}
    </div></AbsoluteFill>;
};

const Barre: React.FC<{ s: Scene; fr: number }> = ({ s, fr }) => {
  const g = va(fr, 20, 34, Easing.bezier(0.6, 0, 0.1, 1)), L = 1680;
  return <><Mots t={s.titre} fr={fr} style={{ position: "absolute", left: 120, top: 190, font: `400 100px ${ANTON}`, color: "#fff", textTransform: "uppercase" }} />
    {[[s.a, s.la, 0, CREME, N], [s.b, s.lb, s.a, O, "#fff"]].map(([v, l, x, c, t]: any, i) => <div key={i} style={{ position: "absolute", left: 120 + (L * x) / 100 * g + (i ? 8 : 0), top: 420, height: 270, width: Math.max(0, (L * v) / 100 * g - 8), background: c, overflow: "hidden", color: t }}>
      <div style={{ position: "absolute", left: 36, top: 26, whiteSpace: "nowrap", font: `400 170px ${ANTON}`, lineHeight: 1.05 }}>{Math.round(v * g)} %</div><div style={{ position: "absolute", left: 40, bottom: 20, font: `800 36px ${MONT}` }}>{l}</div></div>)}
    <Mots t={s.petit} fr={fr} debut={58} pas={1.5} style={{ position: "absolute", left: 124, top: 760, width: 1560, font: `600 36px ${MONT}`, lineHeight: 1.4, color: CREME }} /></>;
};

const Contenu: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr, n }) => {
  switch (s.type) {
    case "chiffre": return <Chiffre s={s} fr={fr} n={n} />;
    case "points": return <Points s={s} fr={fr} n={n} />;
    case "frise": return <Frise s={s} fr={fr} n={n} />;
    case "barre": return <Barre s={s} fr={fr} />;
    case "citation": return <>
      <div style={{ position: "absolute", left: 84, top: 190, font: `400 300px ${ANTON}`, lineHeight: 1, color: O, transform: `scale(${1.6 - 0.6 * va(fr, 0, 12)})`, transformOrigin: "0 0" }}>«</div>
      <Mots t={s.texte} fr={fr} debut={6} pas={Math.min(4, (n * 0.5) / s.texte.split(" ").length)} style={{ position: "absolute", left: 340, top: 270, width: 1440, font: `800 66px ${MONT}`, lineHeight: 1.32, color: "#fff" }} />
      <div style={{ position: "absolute", left: 340, top: 840, font: `600 33px ${MONT}`, color: CREME, opacity: va(fr, 20, 14), borderLeft: `8px solid ${O}`, paddingLeft: 22 }}>{s.auteur}</div></>;
    case "texte": { const k = s.lignes.length; return <>
      {s.lignes.map((l: string, i: number) => <Mots key={i} t={l} fr={fr} debut={4 + i * Math.min(75, n * 0.36)} pas={3} style={{ position: "absolute", left: 120, top: (k === 1 ? 390 : 285) + i * 205, width: 1720, font: `400 ${s.lignes.some((x: string) => x.length > 34) ? 118 : 146}px ${ANTON}`, lineHeight: 1.2, color: "#fff", textTransform: "uppercase" }} />)}
      <div style={{ position: "absolute", left: 124, top: 812, width: 1640, font: `600 32px ${MONT}`, lineHeight: 1.4, color: CREME, opacity: va(fr, 24, 14) }}>{s.petit}</div>
      {s.partenaire && <div style={{ position: "absolute", left: 124, top: 640, background: "#fff", color: N, padding: "16px 28px", font: `800 38px ${MONT}`, transform: `translateX(${(1 - va(fr, 16, 16)) * -900}px)` }}>Média partenaire : Décrypter l'Afrique · <span style={{ color: "#c24f00" }}>abonne-toi</span></div>}</>; }
    case "titre": return <>
      <div style={{ position: "absolute", left: 120, top: 330, width: 18, height: 430 * va(fr, 0, 16), background: O }} />
      <Mots t={s.texte} fr={fr} debut={4} pas={4} style={{ position: "absolute", left: 176, top: 310, width: 1560, font: `400 164px ${ANTON}`, lineHeight: 1.14, color: "#fff", textTransform: "uppercase" }} />
      <Mots t={s.sous} fr={fr} debut={34} style={{ position: "absolute", left: 180, top: 712, font: `800 50px ${MONT}`, color: O }} /></>;
    default: return null;
  }
};

const Chapitre: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr, n }) => {
  const a = va(fr, 0, 9), b = va(fr, n - 7, 7, Easing.in(Easing.cubic));
  return <AbsoluteFill style={{ background: N, overflow: "hidden" }}>
    <div style={{ position: "absolute", inset: 0, background: O, clipPath: `polygon(0 0, ${115 * a}% 0, ${115 * a - 15}% 100%, 0 100%)` }} />
    <div style={{ position: "absolute", left: 90 - 60 * (fr / n), top: 40, font: `400 900px ${ANTON}`, lineHeight: 1.1, color: "rgba(0,0,0,.13)" }}>{s.num}</div>
    <Mots t={s.texte} fr={fr} debut={5} pas={2} style={{ position: "absolute", left: 620, top: 400, width: 1240, font: `400 158px ${ANTON}`, lineHeight: 1.12, color: "#fff", textTransform: "uppercase" }} />
    <div style={{ position: "absolute", inset: 0, background: N, clipPath: `polygon(0 0, ${115 * b}% 0, ${115 * b - 15}% 100%, 0 100%)` }} />
  </AbsoluteFill>;
};

const Extrait: React.FC<{ s: Scene; fr: number; n: number }> = ({ s, fr }) => {
  const a = va(fr, 0, 14);
  return <><div style={{ position: "absolute", left: 236, top: 118, width: 1448, height: 814, outline: `5px solid ${O}`, transform: `scale(${0.9 + 0.1 * a})`, opacity: Math.min(1, a * 2) }}>
    <OffthreadVideo src={f(s.fichier)} style={{ width: "100%", height: "100%" }} volume={(x) => Math.min(1, x / 8)} /></div>
    <div style={{ position: "absolute", left: 236, top: 954, transform: `translateX(${(1 - va(fr, 12, 14)) * -1800}px)`, display: "flex", alignItems: "center", gap: 22 }}>
      <span style={{ background: O, color: "#fff", font: `800 28px ${MONT}`, padding: "10px 18px" }}>EXTRAIT</span><span style={{ font: `700 34px ${MONT}`, color: "#fff" }}>{s.legende}</span></div>
    <div style={{ position: "absolute", right: 236, top: 1018, font: `500 23px ${MONT}`, color: "rgba(255,255,255,.65)" }}>{s.credit}</div></>;
};

const Fin: React.FC<{ fr: number }> = ({ fr }) => { const a = spring({ frame: fr, fps: FPS, config: { damping: 13 } }); return <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
  <Img src={f("logo-decide-media.jpg")} style={{ width: 380, transform: `scale(${a})` }} />
  <div style={{ marginTop: 40, font: `800 52px ${MONT}`, color: "#fff", opacity: va(fr, 14, 12) }}>Comprendre pour décider</div>
  <div style={{ marginTop: 34, background: O, color: "#fff", font: `800 44px ${MONT}`, padding: "18px 46px", transform: `scale(${spring({ frame: fr - 45, fps: FPS, config: { damping: 9 } })})` }}>Abonne-toi</div></AbsoluteFill>; };

const Une: React.FC<{ s: Scene; i: number; n: number; rubrique: string; debut: number; total: number }> = ({ s, i, n, rubrique, debut, total }) => {
  const fr = useCurrentFrame(), photo = s.photo ?? (i % 2 ? "yaounde" : "palais"), sansFond = s.type === "extrait";
  if (s.type === "chapitre") return <Chapitre s={s} fr={fr} n={n} />;
  return <AbsoluteFill>
    <Fond photo={sansFond || s.type === "chiffre" ? undefined : photo} fr={fr} n={n} sombre={s.type === "titre" ? 0.62 : s.photo ? 0.7 : 0.82} flou={s.type === "titre" ? 1 : s.photo ? 2 : 5} />
    {s.type === "extrait" ? <Extrait s={s} fr={fr} n={n} /> : s.type === "fin" ? <Fin fr={fr} /> : <Contenu s={s} fr={fr} n={n} />}
    <Cadre rubrique={s.type === "titre" || s.type === "fin" ? "" : rubrique} credit={sansFond ? undefined : CREDITS[photo]} p={(debut + fr) / total} />
    {s.voix && <Audio src={f(`${String(i).padStart(2, "0")}.wav`)} />}
  </AbsoluteFill>;
};

export const LongDecide: React.FC<LongScript> = (sc) => {
  let t = 0, rub = ""; const total = dureeLong(sc);
  return <AbsoluteFill style={{ background: N }}><Polices />{sc.segments.map((s, i) => { const n = duree(s), d = t; t += n; if (s.type === "chapitre") rub = s.texte;
    return <Sequence key={i} from={d} durationInFrames={n}><Une s={s} i={i} n={n} rubrique={rub} debut={d} total={total} /></Sequence>; })}</AbsoluteFill>;
};
