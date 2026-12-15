import { fontStack, isScript } from "@/lib/fonts";

const areaStyle = (a, plate, align) => ({
  left: `${a.x}%`, top: `${a.y}%`, width: `${a.w}%`, height: `${a.h}%`,
  background: plate || "transparent", textAlign: align,
  alignItems: align === "left" ? "flex-start" : "center",
});

const Title = ({ v, text }) => (
  <div className="inv-title" style={{
    fontFamily: fontStack(v.display), color: v.color,
    textTransform: v.caps ? "uppercase" : "none",
    fontSize: isScript(v.display) ? "18cqw" : v.caps ? "14cqw" : "16cqw",
  }}>{text}</div>
);

const Line = ({ v, text }) => (
  <div className="inv-line" style={{ fontFamily: fontStack(v.accent), color: v.accent_color }}>{text}</div>
);

const Meta = ({ v, items, solo }) => (
  <div className="inv-meta" style={{ fontFamily: fontStack(v.accent), color: v.accent_color, fontSize: solo ? "9cqw" : undefined }}>
    {items.filter(Boolean).map((t) => <span key={t}>{t}</span>)}
  </div>
);

// Live HTML text laid over the artwork inside the recipe's text areas.
export const InviteText = ({ template, variantIndex = 0, areas, content }) => {
  const v = template.variants[variantIndex] || template.variants[0];
  const list = areas || template.text_areas;
  const meta = [content.when, content.where];
  return list.map((a, i) => (
    <div key={i} className="inv-area" style={areaStyle(a, template.plate, template.align)}>
      {i === 0 && <Title v={v} text={content.title} />}
      {i === 0 && <Line v={v} text={content.line} />}
      {(list.length === 1 || i === 1) && <Meta v={v} items={meta} solo={i === 1} />}
    </div>
  ));
};
