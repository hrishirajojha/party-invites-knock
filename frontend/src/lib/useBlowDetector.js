import { useEffect, useRef, useState } from "react";

// Asks for the microphone only when start() is called from a tap; a short strong breath counts as a blow.
export const useBlowDetector = (onBlow, active) => {
  const [state, setState] = useState("off");
  const stop = useRef(() => {});
  const blowRef = useRef(onBlow);
  blowRef.current = onBlow;
  useEffect(() => () => stop.current(), []);
  useEffect(() => { if (!active) stop.current(); }, [active]);

  const start = async (e) => {
    e?.stopPropagation();
    if (state === "on" || state === "asking") return;
    setState("asking");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false } });
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const an = ctx.createAnalyser();
      an.fftSize = 1024;
      ctx.createMediaStreamSource(stream).connect(an);
      const buf = new Float32Array(an.fftSize);
      let loud = 0, raf = 0;
      stop.current = () => { cancelAnimationFrame(raf); stream.getTracks().forEach((t) => t.stop()); ctx.close().catch(() => {}); stop.current = () => {}; };
      const tick = () => {
        an.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i += 1) sum += buf[i] * buf[i];
        loud = Math.sqrt(sum / buf.length) > 0.12 ? loud + 1 : 0;
        if (loud >= 6) { stop.current(); setState("off"); blowRef.current(); return; }
        raf = requestAnimationFrame(tick);
      };
      setState("on");
      tick();
    } catch { setState("denied"); }
  };
  return { state, start };
};
