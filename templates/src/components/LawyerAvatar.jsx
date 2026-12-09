import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { UserRound } from "lucide-react";
import portraits from "../assets/lawyer-portraits.png";

// Optical face centres and square field widths in the original 1536 × 1024 sheet.
// Align the eyes slightly above the midpoint, keeping the cheeks and chin in the circle.
const frames = {
  "ADV-0001": [258, 202, 398],
  "ADV-0002": [774, 201, 396],
  "ADV-0003": [1296, 203, 400],
  "ADV-0004": [260, 728, 420],
  "ADV-0005": [783, 714, 398],
  "ADV-0006": [1293, 712, 394],
};

let sheet;
function sourceImage(url) {
  if (url === portraits && sheet) return sheet;
  const image = new Image();
  image.decoding = "async";
  image.src = url;
  if (url === portraits) sheet = image;
  return image;
}

// Render straight from the source pixels into the visible device-pixel grid.
export function PortraitCanvas({ src, frame, crop, onError, onReady, ...props }) {
  const ref = useRef(null);
  const [image, setImage] = useState(null);
  const handlers = useRef({});
  handlers.current = { onError, onReady };
  useEffect(() => {
    let active = true;
    const source = sourceImage(src);
    source.decode().then(() => {
      if (!active) return;
      setImage(source);
      handlers.current.onReady?.(source.naturalWidth, source.naturalHeight);
    }).catch(() => { if (active) handlers.current.onError?.(); });
    return () => { active = false; };
  }, [src]);
  useLayoutEffect(() => {
    if (!image) return;
    const canvas = ref.current;
    const paint = () => {
      const side = Math.round(canvas.getBoundingClientRect().width * (window.devicePixelRatio || 1));
      if (!side) return;
      const w = image.naturalWidth, h = image.naturalHeight;
      const length = frame ? frame[2] * w / 1536 : Math.min(w, h) / (crop?.zoom || 1);
      const x = frame ? frame[0] * w / 1536 - length / 2 : (w - length) * (crop?.x ?? .5);
      const y = frame ? frame[1] * h / 1024 - length / 2 : (h - length) * (crop?.y ?? .5);
      if (canvas.width !== side || canvas.height !== side) canvas.width = canvas.height = side;
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, side, side);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(image, x, y, length, length, 0, 0, side, side);
    };
    paint();
    const observer = new ResizeObserver(paint);
    observer.observe(canvas);
    window.addEventListener("resize", paint);
    return () => { observer.disconnect(); window.removeEventListener("resize", paint); };
  }, [image, frame, crop]);
  return <canvas ref={ref} aria-hidden="true" {...props} />;
}

export default function LawyerAvatar({ provider, size = 48 }) {
  const [failed, setFailed] = useState(null);
  const url = provider.photo_url;
  const frame = provider.is_demo ? frames[provider.license_no] : null;
  const custom = url && failed !== url;
  const props = { className: "avatar lawyer-face", "data-large": size > 88 || undefined, style: { "--size": size + "px" } };
  if (custom || frame) {
    return <PortraitCanvas {...props} key={custom ? url : provider.license_no} src={custom ? url : portraits}
      frame={custom ? null : frame} onError={() => setFailed(url)} />;
  }
  return <span {...props} aria-hidden="true"><UserRound size={Math.round(size * .53)} strokeWidth={1.6} /></span>;
}

