import { useEffect, useState } from "react";

// pictures already fetched and decoded; kept referenced so the browser keeps them ready to paint
const done = new Set();
const keep = [];
export const isDecoded = (src) => done.has(src);

const decodeOne = (src) => {
  if (done.has(src)) return Promise.resolve();
  const img = new Image();
  img.fetchPriority = "high";
  img.src = src;
  keep.push(img);
  return (img.decode ? img.decode() : new Promise((ok, no) => { img.onload = ok; img.onerror = no; }))
    .then(() => { done.add(src); })
    .catch(() => { done.add(src); });  // a broken picture must not keep the invite shut
};

// true once every picture has been fetched and decoded
export const useDecoded = (srcs, on = true) => {
  const list = on ? srcs.filter(Boolean) : [];
  const key = list.join("|");
  const [readyKey, setReadyKey] = useState(() => (list.length && list.every(isDecoded) ? key : null));
  useEffect(() => {
    if (!list.length) return undefined;
    let live = true;
    Promise.all(list.map(decodeOne)).then(() => { if (live) setReadyKey(key); });
    return () => { live = false; };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return list.length > 0 && readyKey === key;
};
